"""Authentication: Google OAuth and API tokens."""

import hashlib
import os
import secrets
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, Security
from fastapi.responses import RedirectResponse
from fastapi.security import APIKeyHeader

from ordo.db.connection import get_db

router = APIRouter(prefix="/auth", tags=["auth"])

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# Google OAuth settings (set via environment variables)
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.environ.get("GOOGLE_REDIRECT_URI", "http://localhost:8000/auth/callback")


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


# --- Google OAuth Flow ---


@router.get("/login")
async def login() -> RedirectResponse:
    """Redirect to Google OAuth consent screen."""
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=500, detail="Google OAuth not configured")

    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "consent",
    }
    url = f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"
    return RedirectResponse(url)


@router.get("/callback")
async def callback(
    request: Request, code: str | None = None, error: str | None = None
) -> dict[str, str]:
    """Handle Google OAuth callback."""
    if error:
        raise HTTPException(status_code=400, detail=f"OAuth error: {error}")
    if not code:
        raise HTTPException(status_code=400, detail="Missing authorization code")

    # Exchange code for tokens
    import httpx

    async with httpx.AsyncClient() as client:
        token_response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": GOOGLE_REDIRECT_URI,
            },
        )

        if token_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to exchange code for token")

        tokens = token_response.json()
        access_token = tokens.get("access_token")

        # Get user info
        userinfo_response = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        if userinfo_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to get user info")

        userinfo = userinfo_response.json()

    # Create or update user
    db = get_db()
    user = db.get_or_create_user(
        email=userinfo["email"],
        google_id=userinfo.get("id"),
    )

    # Generate API token for the user
    token = generate_token()
    db.create_api_token(user.id, hash_token(token), "oauth-generated")

    # TODO: Set session cookie instead of returning token directly
    # For now, return the token (user should save it)
    return {
        "message": "Login successful",
        "email": user.email,
        "api_token": token,
        "note": "Save this token - it won't be shown again",
    }


# --- API Token Management ---


@router.post("/tokens")
async def create_token(
    name: str = "cli",
    user_id: int = Depends(verify_api_key),
) -> dict[str, str]:
    """Create a new API token for the authenticated user."""
    db = get_db()
    token = generate_token()
    db.create_api_token(user_id, hash_token(token), name)
    return {
        "token": token,
        "name": name,
        "note": "Save this token - it won't be shown again",
    }
