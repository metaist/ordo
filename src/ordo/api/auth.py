"""Authentication: Google OAuth and API tokens."""

import hashlib
import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from ordo.db.connection import get_db

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def hash_token(token: str) -> str:
    """Hash an API token for storage."""
    return hashlib.sha256(token.encode()).hexdigest()


def generate_token() -> str:
    """Generate a new API token."""
    return secrets.token_urlsafe(32)


async def verify_api_key(api_key: str | None = Security(api_key_header)) -> int:
    """Verify API key and return user_id."""
    if not api_key:
        raise HTTPException(status_code=401, detail="Missing API key")

    db = get_db()
    user_id = db.verify_api_token(hash_token(api_key))
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid API key")

    return user_id


# TODO: Google OAuth implementation
# - /auth/google/login -> redirect to Google
# - /auth/google/callback -> handle callback, create/update user, set session
