import json
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool
from ..models import db
from ..schemas import Chat, Title, Vote
from ..services.auth import user, owned
from ..services.provider import PROMPTS
from ..services import rag
from .. import config

router = APIRouter()


@router.get("/config")
def settings():
    return {
        "modes": list(PROMPTS),
        "models": config.MODELS,
        "provider": config.PROVIDER,
    }


@router.get("/chats")
def chats(q: str = "", u=Depends(user)):
    with db() as c:
        return [
            dict(r)
            for r in c.execute(
                """SELECT id,title,mode,created FROM conversations c WHERE user_id=? AND
        (instr(lower(title),lower(?)) OR EXISTS(SELECT 1 FROM messages WHERE conversation_id=c.id AND instr(lower(content),lower(?)))) ORDER BY id DESC""",
                (u["id"], q, q),
            )
        ]


@router.post("/chats", status_code=201)
def create(body: Chat, u=Depends(user)):
    if body.mode not in PROMPTS:
        raise HTTPException(422, "Unknown mode")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if (
            u["guest"]
            and c.execute(
                "SELECT count(*) FROM conversations WHERE user_id=?", (u["id"],)
            ).fetchone()[0]
            >= 3
        ):
            raise HTTPException(403, "Guests can keep three conversations.")
        cid = c.execute(
            "INSERT INTO conversations(user_id,title,mode) VALUES(?,?,?)",
            (u["id"], "New conversation", body.mode),
        ).lastrowid
        return owned(c, cid, u["id"])


@router.get("/chats/{cid}")
def detail(cid: int, u=Depends(user)):
    with db() as c:
        chat = owned(c, cid, u["id"])
        chat["messages"] = [
            {**dict(r), "sources": json.loads(r["sources"])}
            for r in c.execute(
                "SELECT m.*, f.rating FROM messages m LEFT JOIN feedback f ON f.message_id=m.id WHERE conversation_id=? ORDER BY m.id",
                (cid,),
            )
        ]
        chat["documents"] = [
            {**dict(r), "stats": json.loads(r["stats"] or "null")}
            for r in c.execute(
                "SELECT id,name,stats FROM documents WHERE conversation_id=?", (cid,)
            )
        ]
        return chat


@router.patch("/chats/{cid}")
def rename(cid: int, body: Title, u=Depends(user)):
    with db() as c:
        owned(c, cid, u["id"])
        c.execute("UPDATE conversations SET title=? WHERE id=?", (body.title, cid))
    return {"ok": True}


@router.delete("/chats/{cid}")
def remove(cid: int, u=Depends(user)):
    with db() as c:
        owned(c, cid, u["id"])
        c.execute("DELETE FROM conversations WHERE id=?", (cid,))
    return {"ok": True}


@router.post("/chats/{cid}/documents")
async def upload(cid: int, file: UploadFile = File(...), u=Depends(user)):
    if u["guest"]:
        raise HTTPException(403, "Create an account to attach documents.")
    with db() as c:
        owned(c, cid, u["id"])
    raw = await file.read(rag.MAX_BYTES + 1)
    name = Path((file.filename or "").replace("\\", "/")).name[:160]
    chunks, stats = await run_in_threadpool(rag.parse, name, raw)
    index = await rag.build(chunks)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        owned(c, cid, u["id"])
        if (
            c.execute(
                "SELECT count(*) FROM documents WHERE conversation_id=?", (cid,)
            ).fetchone()[0]
            >= 8
        ):
            raise HTTPException(409, "A conversation can contain eight documents.")
        c.execute(
            "INSERT INTO documents(conversation_id,name,embedding,index_data,chunks,stats) VALUES(?,?,?,?,?,?)",
            (cid, name, rag.EMBED_ID, index, json.dumps(chunks), json.dumps(stats)),
        )
    return {"name": name, "chunks": len(chunks), "stats": stats}


@router.put("/messages/{mid}/feedback")
def feedback(mid: int, body: Vote, u=Depends(user)):
    with db() as c:
        found = c.execute(
            "SELECT 1 FROM messages m JOIN conversations c ON c.id=m.conversation_id WHERE m.id=? AND m.role='assistant' AND c.user_id=?",
            (mid, u["id"]),
        ).fetchone()
        if not found:
            raise HTTPException(404, "Answer unavailable")
        c.execute(
            "INSERT INTO feedback(message_id,user_id,rating) VALUES(?,?,?) ON CONFLICT(message_id) DO UPDATE SET rating=excluded.rating",
            (mid, u["id"], body.rating),
        )
    return {"ok": True}


@router.get("/analytics")
def analytics(u=Depends(user)):
    with db() as c:

        def rows(query):
            return [dict(r) for r in c.execute(query, (u["id"],))]

        return {
            "conversations": rows(
                "SELECT count(*) n FROM conversations WHERE user_id=?"
            )[0]["n"],
            "messages": rows(
                "SELECT count(*) n FROM messages JOIN conversations c ON c.id=conversation_id WHERE user_id=?"
            )[0]["n"],
            "documents": rows(
                "SELECT count(*) n FROM documents JOIN conversations c ON c.id=conversation_id WHERE user_id=?"
            )[0]["n"],
            **rows(
                "SELECT avg(seconds) latency,sum(tokens) tokens FROM usage WHERE user_id=?"
            )[0],
            "ratings": rows(
                "SELECT count(*) votes,avg(CASE WHEN rating=1 THEN 100.0 ELSE 0 END) positive FROM feedback WHERE user_id=?"
            )[0],
            "daily": rows(
                "SELECT date(created) label,count(*) n FROM usage WHERE user_id=? GROUP BY label ORDER BY label"
            ),
            "modes": rows(
                "SELECT mode label,count(*) n FROM usage WHERE user_id=? GROUP BY mode ORDER BY n DESC"
            ),
        }
