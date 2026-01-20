"""Tests for API endpoints."""

import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ordo.db.connection import set_db_path
from ordo.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Create a test client with temporary database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        set_db_path(Path(tmpdir) / "test.db")
        with TestClient(app) as client:
            yield client


class TestHealth:
    """Tests for health endpoint."""

    def test_health(self, client: TestClient) -> None:
        """Test health check."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


class TestIdeasAPI:
    """Tests for ideas API."""

    def test_create_idea(self, client: TestClient) -> None:
        """Test creating an idea via API."""
        response = client.post(
            "/api/ideas",
            json={"text": "Test idea"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["text"] == "Test idea"
        assert data["status"] == "inbox"

    def test_create_idea_with_location(self, client: TestClient) -> None:
        """Test creating an idea with location."""
        response = client.post(
            "/api/ideas",
            json={
                "text": "Buy groceries",
                "location_name": "store",
                "coords": "40.7128,-74.0060",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["location_name"] == "store"
        assert data["coords"] == "40.7128,-74.0060"

    def test_list_ideas(self, client: TestClient) -> None:
        """Test listing ideas."""
        client.post("/api/ideas", json={"text": "Idea 1"})
        client.post("/api/ideas", json={"text": "Idea 2"})

        response = client.get("/api/ideas")
        assert response.status_code == 200
        ideas = response.json()
        assert len(ideas) == 2

    def test_list_ideas_by_status(self, client: TestClient) -> None:
        """Test filtering ideas by status."""
        client.post("/api/ideas", json={"text": "Inbox idea"})

        response = client.get("/api/ideas?status=inbox")
        assert response.status_code == 200
        ideas = response.json()
        assert len(ideas) == 1


class TestTasksAPI:
    """Tests for tasks API."""

    def test_list_tasks_empty(self, client: TestClient) -> None:
        """Test listing tasks when empty."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []
