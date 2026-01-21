"""Tests for authentication endpoints."""

import tempfile
from collections.abc import Generator
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from ordo.api.auth import generate_token, hash_token
from ordo.db.connection import get_db, set_db_path
from ordo.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Create a test client with temporary database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        set_db_path(Path(tmpdir) / "test.db")
        with TestClient(app) as client:
            yield client


class TestTokenFunctions:
    """Tests for token utility functions."""

    def test_hash_token(self) -> None:
        """Test token hashing is deterministic."""
        token = "test-token-123"
        hash1 = hash_token(token)
        hash2 = hash_token(token)
        assert hash1 == hash2
        assert hash1 != token

    def test_generate_token(self) -> None:
        """Test token generation produces unique tokens."""
        token1 = generate_token()
        token2 = generate_token()
        assert token1 != token2
        assert len(token1) > 20  # urlsafe_b64 of 32 bytes


class TestLoginEndpoint:
    """Tests for /auth/login endpoint."""

    def test_login_no_client_id(self, client: TestClient) -> None:
        """Test login fails when Google OAuth not configured."""
        response = client.get("/auth/login", follow_redirects=False)
        assert response.status_code == 500
        assert "not configured" in response.json()["detail"]

    def test_login_with_client_id(self, client: TestClient) -> None:
        """Test login redirects to Google when configured."""
        with patch("ordo.api.auth.GOOGLE_CLIENT_ID", "test-client-id"):
            response = client.get("/auth/login", follow_redirects=False)
            assert response.status_code == 307
            assert "accounts.google.com" in response.headers["location"]
            assert "test-client-id" in response.headers["location"]


class TestCallbackEndpoint:
    """Tests for /auth/callback endpoint."""

    def test_callback_with_error(self, client: TestClient) -> None:
        """Test callback handles OAuth errors."""
        response = client.get("/auth/callback?error=access_denied")
        assert response.status_code == 400
        assert "OAuth error" in response.json()["detail"]

    def test_callback_missing_code(self, client: TestClient) -> None:
        """Test callback requires authorization code."""
        response = client.get("/auth/callback")
        assert response.status_code == 400
        assert "Missing authorization code" in response.json()["detail"]

    def test_callback_token_exchange_failure(self, client: TestClient) -> None:
        """Test callback handles token exchange failure."""
        mock_response = AsyncMock()
        mock_response.status_code = 400

        with patch("httpx.AsyncClient.post", return_value=mock_response):
            response = client.get("/auth/callback?code=test-code")
            assert response.status_code == 400
            assert "Failed to exchange code" in response.json()["detail"]

    def test_callback_userinfo_failure(self, client: TestClient) -> None:
        """Test callback handles userinfo failure."""
        mock_token_response = AsyncMock()
        mock_token_response.status_code = 200
        mock_token_response.json = lambda: {"access_token": "test-token"}

        mock_userinfo_response = AsyncMock()
        mock_userinfo_response.status_code = 400

        with (
            patch("httpx.AsyncClient.post", return_value=mock_token_response),
            patch("httpx.AsyncClient.get", return_value=mock_userinfo_response),
        ):
            response = client.get("/auth/callback?code=test-code")
            assert response.status_code == 400
            assert "Failed to get user info" in response.json()["detail"]

    def test_callback_success(self, client: TestClient) -> None:
        """Test successful OAuth callback."""
        mock_token_response = AsyncMock()
        mock_token_response.status_code = 200
        mock_token_response.json = lambda: {"access_token": "test-token"}

        mock_userinfo_response = AsyncMock()
        mock_userinfo_response.status_code = 200
        mock_userinfo_response.json = lambda: {
            "email": "test@example.com",
            "id": "google-123",
        }

        with (
            patch("httpx.AsyncClient.post", return_value=mock_token_response),
            patch("httpx.AsyncClient.get", return_value=mock_userinfo_response),
        ):
            response = client.get("/auth/callback?code=test-code")
            assert response.status_code == 200
            data = response.json()
            assert data["message"] == "Login successful"
            assert data["email"] == "test@example.com"
            assert "api_token" in data


class TestTokensEndpoint:
    """Tests for /auth/tokens endpoint."""

    def test_create_token_no_auth(self, client: TestClient) -> None:
        """Test token creation requires authentication."""
        response = client.post("/auth/tokens")
        assert response.status_code == 401
        assert "Missing API key" in response.json()["detail"]

    def test_create_token_invalid_key(self, client: TestClient) -> None:
        """Test token creation rejects invalid API key."""
        response = client.post(
            "/auth/tokens",
            headers={"X-API-Key": "invalid-key"},
        )
        assert response.status_code == 401
        assert "Invalid API key" in response.json()["detail"]

    def test_create_token_success(self, client: TestClient) -> None:
        """Test successful token creation."""
        # Create a user and token first
        db = get_db()
        user = db.get_or_create_user(email="test@example.com")
        token = generate_token()
        db.create_api_token(user.id, hash_token(token), "test")

        response = client.post(
            "/auth/tokens?name=new-token",
            headers={"X-API-Key": token},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "new-token"
        assert "token" in data
