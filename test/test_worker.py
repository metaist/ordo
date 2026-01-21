"""Tests for background worker."""

import asyncio
import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest

from ordo.db.connection import Database, get_db, set_db_path
from ordo.db.models import Idea, IdeaStatus, Task, TaskStatus
from ordo.llm.client import LLMClient, set_llm_client
from ordo.worker.processor import process_inbox, run_worker_once


@pytest.fixture
def db() -> Generator[Database, None, None]:
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        set_db_path(db_path)
        database = get_db()
        yield database


class MockLLMClient(LLMClient):
    """Mock LLM client for testing."""

    def __init__(self, tasks: list[tuple[str, list[int]]] | None = None) -> None:
        self.tasks = tasks or [("Task 1", []), ("Task 2", [0])]

    async def complete(self, prompt: str) -> str:
        return "[]"

    async def break_down_idea(
        self, idea: Idea, existing_tasks: list[Task]
    ) -> list[tuple[str, list[int]]]:
        return self.tasks


class TestProcessInbox:
    """Tests for inbox processing."""

    def test_process_empty_inbox(self, db: Database) -> None:
        """Test processing empty inbox."""
        mock_client = MockLLMClient()
        set_llm_client(mock_client)

        count = asyncio.run(process_inbox())
        assert count == 0

    def test_process_single_idea(self, db: Database) -> None:
        """Test processing a single inbox idea."""
        mock_client = MockLLMClient([("Do something", []), ("Then this", [0])])
        set_llm_client(mock_client)

        # Create an inbox idea
        idea = db.create_idea(text="Build a thing")
        assert idea.status == IdeaStatus.INBOX

        count = asyncio.run(process_inbox())
        assert count == 1

        # Check idea was processed
        updated_idea = db.get_idea(idea.id)
        assert updated_idea is not None
        assert updated_idea.status == IdeaStatus.PROCESSED

        # Check tasks were created
        tasks = db.list_tasks(status=TaskStatus.PROPOSED)
        assert len(tasks) == 2
        assert tasks[0].source_idea_ids == [idea.id]

    def test_process_multiple_ideas(self, db: Database) -> None:
        """Test processing multiple inbox ideas."""
        mock_client = MockLLMClient([("Single task", [])])
        set_llm_client(mock_client)

        # Create multiple ideas
        db.create_idea(text="Idea 1")
        db.create_idea(text="Idea 2")
        db.create_idea(text="Idea 3")

        count = asyncio.run(process_inbox())
        assert count == 3

        # All ideas should be processed
        inbox = db.list_ideas(status=IdeaStatus.INBOX)
        assert len(inbox) == 0

        processed = db.list_ideas(status=IdeaStatus.PROCESSED)
        assert len(processed) == 3

    def test_process_with_existing_tasks(self, db: Database) -> None:
        """Test processing considers existing accepted tasks."""
        mock_client = MockLLMClient([("New task", [])])
        set_llm_client(mock_client)

        # Create an existing accepted task
        idea1 = db.create_idea(text="First idea")
        task1 = db.create_task(text="Existing task", source_idea_ids=[idea1.id])
        db.update_task_status(task1.id, TaskStatus.ACCEPTED)
        db.update_idea_status(idea1.id, IdeaStatus.PROCESSED)

        # Create a new inbox idea
        db.create_idea(text="Second idea")

        count = asyncio.run(process_inbox())
        assert count == 1

        # New task should be created
        proposed = db.list_tasks(status=TaskStatus.PROPOSED)
        assert len(proposed) == 1
        assert proposed[0].text == "New task"

    def test_process_handles_llm_error(self, db: Database) -> None:
        """Test processing continues after LLM error."""

        class ErrorLLMClient(LLMClient):
            def __init__(self) -> None:
                self.call_count = 0

            async def complete(self, prompt: str) -> str:
                return "[]"

            async def break_down_idea(
                self, idea: Idea, existing_tasks: list[Task]
            ) -> list[tuple[str, list[int]]]:
                self.call_count += 1
                if self.call_count == 1:
                    raise RuntimeError("LLM error")
                return [("Task", [])]

        error_client = ErrorLLMClient()
        set_llm_client(error_client)

        # Create two ideas
        db.create_idea(text="Will fail")
        db.create_idea(text="Will succeed")

        count = asyncio.run(process_inbox())
        # Only one succeeded
        assert count == 1

        # First idea still in inbox (failed), second processed
        inbox = db.list_ideas(status=IdeaStatus.INBOX)
        assert len(inbox) == 1
        assert inbox[0].text == "Will fail"


class TestRunWorkerOnce:
    """Tests for worker entry point."""

    def test_run_worker_once(self, db: Database) -> None:
        """Test running worker once."""
        mock_client = MockLLMClient([("Task", [])])
        set_llm_client(mock_client)

        db.create_idea(text="Test idea")

        asyncio.run(run_worker_once())

        # Idea should be processed
        processed = db.list_ideas(status=IdeaStatus.PROCESSED)
        assert len(processed) == 1
