"""Tests for API routes."""

import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ordo.db.connection import get_db, set_db_path
from ordo.db.models import TaskStatus
from ordo.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Create a test client with temporary database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        set_db_path(Path(tmpdir) / "test.db")
        with TestClient(app) as client:
            yield client


class TestIdeaEndpoints:
    """Tests for idea-related endpoints."""

    def test_get_idea(self, client: TestClient) -> None:
        """Test getting an idea by ID."""
        db = get_db()
        idea = db.create_idea(text="Test idea")

        response = client.get(f"/api/ideas/{idea.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["text"] == "Test idea"

    def test_get_idea_not_found(self, client: TestClient) -> None:
        """Test getting non-existent idea."""
        response = client.get("/api/ideas/9999")
        assert response.status_code == 404

    def test_delete_idea(self, client: TestClient) -> None:
        """Test deleting an idea."""
        db = get_db()
        idea = db.create_idea(text="To be deleted")

        response = client.delete(f"/api/ideas/{idea.id}")
        assert response.status_code == 200
        assert response.json()["status"] == "deleted"

        # Verify deleted
        assert db.get_idea(idea.id) is None

    def test_delete_idea_not_found(self, client: TestClient) -> None:
        """Test deleting non-existent idea."""
        response = client.delete("/api/ideas/9999")
        assert response.status_code == 404


class TestTaskEndpoints:
    """Tests for task-related endpoints."""

    def test_accept_task(self, client: TestClient) -> None:
        """Test accepting a proposed task."""
        # Create an idea and task
        db = get_db()
        idea = db.create_idea(text="Test idea")
        task = db.create_task(text="Test task", source_idea_ids=[idea.id])

        response = client.patch(f"/api/tasks/{task.id}/accept")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "accepted"

    def test_accept_task_not_found(self, client: TestClient) -> None:
        """Test accepting non-existent task."""
        response = client.patch("/api/tasks/9999/accept")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]

    def test_reject_task(self, client: TestClient) -> None:
        """Test rejecting a proposed task."""
        db = get_db()
        idea = db.create_idea(text="Test idea")
        task = db.create_task(text="Test task", source_idea_ids=[idea.id])

        response = client.patch(f"/api/tasks/{task.id}/reject")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"

    def test_reject_task_not_found(self, client: TestClient) -> None:
        """Test rejecting non-existent task."""
        response = client.patch("/api/tasks/9999/reject")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]

    def test_complete_task(self, client: TestClient) -> None:
        """Test marking a task as done."""
        db = get_db()
        idea = db.create_idea(text="Test idea")
        task = db.create_task(text="Test task", source_idea_ids=[idea.id])
        db.update_task_status(task.id, TaskStatus.ACCEPTED)

        response = client.patch(f"/api/tasks/{task.id}/done")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "done"

    def test_complete_task_not_found(self, client: TestClient) -> None:
        """Test completing non-existent task."""
        response = client.patch("/api/tasks/9999/done")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]

    def test_instruct_tasks(self, client: TestClient) -> None:
        """Test sending instruction for tasks."""
        response = client.post(
            "/api/tasks/instruct",
            json={"instruction": "Combine the first two tasks"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "queued"

        # Check that instruction was saved as an idea
        db = get_db()
        ideas = db.list_ideas()
        assert len(ideas) == 1
        assert "[INSTRUCTION]" in ideas[0].text

    def test_list_tasks_by_status(self, client: TestClient) -> None:
        """Test filtering tasks by status."""
        db = get_db()
        idea = db.create_idea(text="Test idea")
        db.create_task(text="Proposed task", source_idea_ids=[idea.id])
        task2 = db.create_task(text="Accepted task", source_idea_ids=[idea.id])
        db.update_task_status(task2.id, TaskStatus.ACCEPTED)

        # Get proposed tasks
        response = client.get("/api/tasks?status=proposed")
        assert response.status_code == 200
        tasks = response.json()
        assert len(tasks) == 1
        assert tasks[0]["text"] == "Proposed task"

        # Get accepted tasks
        response = client.get("/api/tasks?status=accepted")
        assert response.status_code == 200
        tasks = response.json()
        assert len(tasks) == 1
        assert tasks[0]["text"] == "Accepted task"
