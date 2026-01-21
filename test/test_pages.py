"""Tests for HTML page routes."""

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


class TestPages:
    """Tests for HTML page endpoints."""

    def test_index_page(self, client: TestClient) -> None:
        """Test index page renders."""
        response = client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "Capture" in response.text
        assert "idea-text" in response.text

    def test_review_page(self, client: TestClient) -> None:
        """Test review page renders."""
        response = client.get("/review")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "Proposed tasks" in response.text
        assert "instruction" in response.text

    def test_tasks_page(self, client: TestClient) -> None:
        """Test tasks page renders."""
        response = client.get("/tasks")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "Active tasks" in response.text
