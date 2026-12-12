import sqlite3
from fastapi import APIRouter, HTTPException
from ..models import db
from ..schemas import Credentials
from ..services.auth import hash_password, verify, token

router = APIRouter(prefix="/auth")


@router.post("/guest")
def guest():
    with db() as c:
        c.execute(
            "DELETE FROM users WHERE guest=1 AND created < datetime('now','-1 day')"
        )
        return token(c.execute("INSERT INTO users(guest) VALUES(1)").lastrowid, True)


@router.post("/register", status_code=201)
def register(body: Credentials):
    try:
        with db() as c:
            uid = c.execute(
                "INSERT INTO users(email,password,guest) VALUES(?,?,0)",
                (body.email.strip().lower(), hash_password(body.password)),
            ).lastrowid
            return token(uid, False)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Email unavailable")


@router.post("/login")
def login(body: Credentials):
    with db() as c:
        row = c.execute(
            "SELECT * FROM users WHERE email=?", (body.email.strip().lower(),)
        ).fetchone()
    if not row or not verify(body.password, row["password"]):
        raise HTTPException(401, "Invalid email or password")
    return token(row["id"], False)
