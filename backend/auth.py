
import os
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from dotenv import load_dotenv
load_dotenv()
password_hash = PasswordHash.recommended()

SECRET_KEY = os.getenv("JWT_SECRET")
if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET is missing from .env")

ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 60


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def create_access_token(player_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_MINUTES
    )

    payload = {
        "sub": str(player_id),
        "exp": expires
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def decode_access_token(token: str):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        player_id = payload.get("sub")

        if not player_id:
            print("JWT ERROR: Missing subject")
            return None

        return int(player_id)

    except jwt.ExpiredSignatureError:
        print("JWT ERROR: Token has expired")
        return None

    except jwt.InvalidTokenError as e:
        print("JWT ERROR:", type(e).__name__, str(e))
        return None

    except (ValueError, TypeError) as e:
        print("JWT ERROR:", type(e).__name__, str(e))
        return None

