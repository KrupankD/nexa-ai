import hashlib
import hmac
import secrets
import time
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from ..config import SECRET
from ..models import db


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(
        password.encode(),
        salt=bytes.fromhex(salt),
        n=2**15,
        r=8,
        p=1,
        maxmem=64 * 1024**2,
    )
    return salt + "." + digest.hex()


def verify(password, encoded):
    return hmac.compare_digest(hash_password(password, encoded.split(".")[0]), encoded)


def token(uid, guest):
    return {
        "token": jwt.encode(
            {"sub": str(uid), "exp": int(time.time()) + (3600 if guest else 86400)},
            SECRET,
            algorithm="HS256",
        ),
        "guest": bool(guest),
    }


def user(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    try:
        uid = int(
            jwt.decode(
                credentials.credentials,
                SECRET,
                algorithms=["HS256"],
                options={"require": ["sub", "exp"]},
            )["sub"]
        )
    except (ValueError, jwt.InvalidTokenError):
        raise HTTPException(401, "Session expired. Sign in again.")
    with db() as c:
        row = c.execute("SELECT id,guest FROM users WHERE id=?", (uid,)).fetchone()
    if not row:
        raise HTTPException(401, "Unknown account")
    return dict(row)


def owned(c, cid, uid):
    row = c.execute(
        "SELECT * FROM conversations WHERE id=? AND user_id=?", (cid, uid)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Conversation unavailable")
    return dict(row)
