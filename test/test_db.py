"""Tests for database operations."""

import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest

from ordo.db.connection import Database
from ordo.db.models import IdeaStatus, TaskStatus


@pytest.fixture
def db() -> Generator[Database, None, None]:
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        database = Database(db_path)
        yield database
        database.close()


class TestIdeas:
    """Tests for idea operations."""

    def test_create_idea(self, db: Database) -> None:
        """Test creating an idea."""
        idea = db.create_idea(text="Test idea")
        assert idea.id == 1
        assert idea.text == "Test idea"
        assert idea.status == IdeaStatus.INBOX
        assert idea.location_name is None
        assert idea.coords is None

    def test_create_idea_with_location(self, db: Database) -> None:
        """Test creating an idea with location."""
        idea = db.create_idea(
            text="Buy milk",
            location_name="grocery store",
            coords="40.7128,-74.0060",
        )
        assert idea.location_name == "grocery store"
        assert idea.coords == "40.7128,-74.0060"

    def test_list_ideas(self, db: Database) -> None:
        """Test listing ideas."""
        db.create_idea(text="Idea 1")
        db.create_idea(text="Idea 2")
        ideas = db.list_ideas()
        assert len(ideas) == 2

    def test_list_ideas_by_status(self, db: Database) -> None:
        """Test filtering ideas by status."""
        db.create_idea(text="Inbox idea")
        idea2 = db.create_idea(text="Processed idea")
        db.update_idea_status(idea2.id, IdeaStatus.PROCESSED)

        inbox = db.list_ideas(status=IdeaStatus.INBOX)
        assert len(inbox) == 1
        assert inbox[0].text == "Inbox idea"

        processed = db.list_ideas(status=IdeaStatus.PROCESSED)
        assert len(processed) == 1
        assert processed[0].text == "Processed idea"

    def test_update_idea_status(self, db: Database) -> None:
        """Test updating idea status."""
        idea = db.create_idea(text="Test")
        assert idea.status == IdeaStatus.INBOX

        updated = db.update_idea_status(idea.id, IdeaStatus.PROCESSED)
        assert updated is not None
        assert updated.status == IdeaStatus.PROCESSED

    def test_get_idea_not_found(self, db: Database) -> None:
        """Test getting non-existent idea returns None."""
        result = db.get_idea(9999)
        assert result is None

    def test_delete_idea(self, db: Database) -> None:
        """Test deleting an idea."""
        idea = db.create_idea(text="To delete")
        db.delete_idea(idea.id)
        assert db.get_idea(idea.id) is None


class TestTasks:
    """Tests for task operations."""

    def test_create_task(self, db: Database) -> None:
        """Test creating a task."""
        idea = db.create_idea(text="Source idea")
        task = db.create_task(text="Do something", source_idea_ids=[idea.id])
        assert task.id == 1
        assert task.text == "Do something"
        assert task.source_idea_ids == [idea.id]
        assert task.status == TaskStatus.PROPOSED
        assert task.dependencies == []

    def test_create_task_with_dependencies(self, db: Database) -> None:
        """Test creating a task with dependencies."""
        idea = db.create_idea(text="Source")
        task1 = db.create_task(text="First", source_idea_ids=[idea.id])
        task2 = db.create_task(
            text="Second",
            source_idea_ids=[idea.id],
            dependencies=[task1.id],
        )
        assert task2.dependencies == [task1.id]

    def test_list_tasks_by_status(self, db: Database) -> None:
        """Test filtering tasks by status."""
        idea = db.create_idea(text="Source")
        db.create_task(text="Proposed", source_idea_ids=[idea.id])
        task2 = db.create_task(text="Accepted", source_idea_ids=[idea.id])
        db.update_task_status(task2.id, TaskStatus.ACCEPTED)

        proposed = db.list_tasks(status=TaskStatus.PROPOSED)
        assert len(proposed) == 1
        assert proposed[0].text == "Proposed"

        accepted = db.list_tasks(status=TaskStatus.ACCEPTED)
        assert len(accepted) == 1
        assert accepted[0].text == "Accepted"

    def test_update_task_status(self, db: Database) -> None:
        """Test updating task status."""
        idea = db.create_idea(text="Source")
        task = db.create_task(text="Test", source_idea_ids=[idea.id])
        assert task.status == TaskStatus.PROPOSED

        updated = db.update_task_status(task.id, TaskStatus.ACCEPTED)
        assert updated is not None
        assert updated.status == TaskStatus.ACCEPTED


class TestUsers:
    """Tests for user operations."""

    def test_create_user(self, db: Database) -> None:
        """Test creating a user."""
        user = db.get_or_create_user(email="test@example.com")
        assert user.id == 1
        assert user.email == "test@example.com"

    def test_get_existing_user(self, db: Database) -> None:
        """Test getting an existing user."""
        user1 = db.get_or_create_user(email="test@example.com")
        user2 = db.get_or_create_user(email="test@example.com")
        assert user1.id == user2.id

    def test_api_token(self, db: Database) -> None:
        """Test API token creation and verification."""
        user = db.get_or_create_user(email="test@example.com")
        token_hash = "abc123hash"
        db.create_api_token(user.id, token_hash, "Test token")

        verified_user_id = db.verify_api_token(token_hash)
        assert verified_user_id == user.id

        invalid = db.verify_api_token("invalid")
        assert invalid is None
