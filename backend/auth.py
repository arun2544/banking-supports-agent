import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from fastapi import HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from pwdlib import PasswordHash

load_dotenv()

SECRET_KEY = os.getenv("JWT_SECRET")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET is missing from .env")

password_hash = PasswordHash.recommended()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


# Demo user hashes are stored in .env
DEMO_USERS = {
    "alice": {
        "user_id": "u1",
        "password_hash": os.getenv("DEMO_ALICE_PASSWORD_HASH", ""),
    },
    "bob": {
        "user_id": "u2",
        "password_hash": os.getenv("DEMO_BOB_PASSWORD_HASH", ""),
    },
}


def create_access_token(user_id: str):
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": user_id,
        "exp": expire,
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def authenticate_user(username: str, password: str):
    user = DEMO_USERS.get(username.lower())

    if not user:
        return None

    stored_hash = user["password_hash"]

    if not stored_hash:
        return None

    try:
        valid_password = password_hash.verify(
            password,
            stored_hash,
        )
    except Exception:
        return None

    if not valid_password:
        return None

    return user["user_id"]


def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )

        user_id = payload.get("sub")

        if user_id not in {"u1", "u2"}:
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token",
            )

        return user_id

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )