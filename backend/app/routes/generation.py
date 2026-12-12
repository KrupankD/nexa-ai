import json
import logging
import time
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from .. import config
from ..models import db
from ..schemas import Turn
from ..services import provider, rag
from ..services.auth import user, owned
from ..services.schedules import cited_schedule

router = APIRouter()
active = set()


def event(**payload):
    return json.dumps(payload, ensure_ascii=False) + "\n"


@router.post("/chats/{cid}/stream")
async def generate(cid: int, body: Turn, u=Depends(user)):
    if body.model not in config.MODELS:
        raise HTTPException(422, "Choose a configured model")
    with db() as c:
        chat = owned(c, cid, u["id"])
        if cid in active:
            raise HTTPException(409, "An answer is already being generated")
        history = [
            dict(r)
            for r in c.execute(
                "SELECT id,role,content FROM (SELECT * FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 24) ORDER BY id",
                (cid,),
            )
        ]
        docs = [
            dict(r)
            for r in c.execute(
                "SELECT * FROM documents WHERE conversation_id=?", (cid,)
            )
        ]
        if (
            u["guest"]
            and c.execute(
                "SELECT count(*) FROM usage WHERE user_id=?", (u["id"],)
            ).fetchone()[0]
            >= 10
        ):
            raise HTTPException(403, "Guest allowance used. Register to continue.")
    previous = None
    question = body.content.strip()
    if body.regenerate:
        if len(history) < 2 or history[-1]["role"] != "assistant":
            raise HTTPException(409, "No completed answer to regenerate")
        previous = history.pop()["id"]
        question = history.pop()["content"]
    if not question:
        raise HTTPException(422, "Enter a question")
    active.add(cid)

    async def events():
        started = time.monotonic()
        answer = ""
        tokens = None
        try:
            search = " ".join(
                [m["content"][-400:] for m in history[-2:] if m["role"] == "user"]
                + [question]
            )
            evidence = await rag.retrieve(docs, search) if docs else []
            if chat["mode"] == "Data Analysis Assistant":
                evidence = [
                    {
                        "name": d["name"],
                        "page": None,
                        "text": "Computed statistics: " + d["stats"][:12000],
                    }
                    for d in docs
                    if d["stats"] != "null"
                ] + evidence
            direct = cited_schedule(question, evidence) if chat["mode"] == "Document Question Answering" else None
            if direct:
                answer = direct
                yield event(delta=answer)
            elif not evidence and (docs or chat["mode"] == "Document Question Answering"):
                answer = (
                    "I couldn't find supporting information in the attached documents."
                    if docs
                    else "Attach a document so I can answer from its contents."
                )
                yield event(delta=answer)
            else:
                prompt = provider.messages(chat["mode"], history, question, evidence)
                async for delta, count in provider.stream(body.model, prompt):
                    if count is not None:
                        tokens = count
                    if delta:
                        answer += delta
                        yield event(delta=delta)
                        if len(answer) > 60000:
                            break
            if not answer.strip():
                raise ValueError("Empty response")
            with db() as c:
                owned(c, cid, u["id"])
                if previous:
                    c.execute("DELETE FROM messages WHERE id=?", (previous,))
                else:
                    c.execute(
                        "INSERT INTO messages(conversation_id,role,content) VALUES(?,'user',?)",
                        (cid, question),
                    )
                c.execute(
                    "INSERT INTO messages(conversation_id,role,content,sources) VALUES(?,'assistant',?,?)",
                    (cid, answer, json.dumps(evidence)),
                )
                if chat["title"] == "New conversation":
                    c.execute(
                        "UPDATE conversations SET title=? WHERE id=? AND title='New conversation'",
                        (question[:64], cid),
                    )
                c.execute(
                    "INSERT INTO usage(user_id,conversation_id,mode,seconds,tokens) VALUES(?,?,?,?,?)",
                    (u["id"], cid, chat["mode"], time.monotonic() - started, tokens),
                )
            yield event(done=True)
        except Exception as exc:
            logging.getLogger("nexa").warning(
                json.dumps({
    "event": "generation_failed",
    "type": type(exc).__name__,
    "upstream_status": getattr(getattr(exc, "response", None), "status_code", None),
})
            )
            yield event(
                error="Generation failed. Check the backend model, credentials and embedding configuration."
            )
        finally:
            active.discard(cid)

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
