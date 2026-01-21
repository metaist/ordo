"""Tests for LLM client."""

import os
import tempfile
from collections.abc import Generator
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from ordo.db.connection import Database
from ordo.db.models import Idea, IdeaStatus, Task, TaskStatus
from ordo.llm.client import (
    AnthropicClient,
    LLMClient,
    OpenAIClient,
    OpenRouterClient,
    get_llm_client,
    set_llm_client,
)


@pytest.fixture
def db() -> Generator[Database, None, None]:
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        database = Database(db_path)
        yield database
        database.close()


class MockLLMClient(LLMClient):
    """Mock LLM client for testing."""

    def __init__(self, response: str) -> None:
        self.response = response

    async def complete(self, prompt: str) -> str:
        return self.response


class TestLLMClientSelection:
    """Tests for LLM client selection based on environment."""

    def test_get_llm_client_no_keys(self) -> None:
        """Test error when no API keys configured."""
        set_llm_client(None)  # type: ignore[arg-type]
        with (
            patch.dict(os.environ, {}, clear=True),
            patch("ordo.llm.client._llm_client", None),
            pytest.raises(RuntimeError, match="No LLM API key configured"),
        ):
            # Clear any cached environment variables
            import ordo.llm.client

            ordo.llm.client._llm_client = None
            get_llm_client()

    def test_get_llm_client_openrouter(self) -> None:
        """Test OpenRouter client selection."""
        import ordo.llm.client

        ordo.llm.client._llm_client = None
        with patch.dict(
            os.environ,
            {"OPENROUTER_API_KEY": "test-key", "OPENROUTER_MODEL": "test-model"},
            clear=True,
        ):
            client = get_llm_client()
            assert isinstance(client, OpenRouterClient)
            assert client.api_key == "test-key"
            assert client.model == "test-model"

    def test_get_llm_client_anthropic(self) -> None:
        """Test Anthropic client selection."""
        import ordo.llm.client

        ordo.llm.client._llm_client = None
        with patch.dict(
            os.environ,
            {"ANTHROPIC_API_KEY": "test-key", "ANTHROPIC_MODEL": "claude-test"},
            clear=True,
        ):
            client = get_llm_client()
            assert isinstance(client, AnthropicClient)
            assert client.api_key == "test-key"
            assert client.model == "claude-test"

    def test_get_llm_client_openai(self) -> None:
        """Test OpenAI client selection."""
        import ordo.llm.client

        ordo.llm.client._llm_client = None
        with patch.dict(
            os.environ,
            {"OPENAI_API_KEY": "test-key", "OPENAI_MODEL": "gpt-test"},
            clear=True,
        ):
            client = get_llm_client()
            assert isinstance(client, OpenAIClient)
            assert client.api_key == "test-key"
            assert client.model == "gpt-test"

    def test_set_llm_client(self) -> None:
        """Test manually setting LLM client."""
        mock_client = MockLLMClient("test")
        set_llm_client(mock_client)

        client = get_llm_client()
        assert client is mock_client


class TestOpenRouterClient:
    """Tests for OpenRouter API client."""

    @pytest.mark.asyncio
    async def test_complete(self) -> None:
        """Test OpenRouter completion."""
        client = OpenRouterClient("test-key", "test-model")

        mock_response = AsyncMock()
        mock_response.status_code = 200
        # json() is not async in httpx, so use regular return_value
        mock_response.json = lambda: {"choices": [{"message": {"content": "Test response"}}]}
        mock_response.raise_for_status = lambda: None

        with patch("httpx.AsyncClient.post", return_value=mock_response):
            result = await client.complete("Test prompt")
            assert result == "Test response"


class TestAnthropicClient:
    """Tests for Anthropic API client."""

    @pytest.mark.asyncio
    async def test_complete(self) -> None:
        """Test Anthropic completion."""
        client = AnthropicClient("test-key", "test-model")

        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.json = lambda: {"content": [{"text": "Test response"}]}
        mock_response.raise_for_status = lambda: None

        with patch("httpx.AsyncClient.post", return_value=mock_response):
            result = await client.complete("Test prompt")
            assert result == "Test response"


class TestOpenAIClient:
    """Tests for OpenAI API client."""

    @pytest.mark.asyncio
    async def test_complete(self) -> None:
        """Test OpenAI completion."""
        client = OpenAIClient("test-key", "test-model")

        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.json = lambda: {"choices": [{"message": {"content": "Test response"}}]}
        mock_response.raise_for_status = lambda: None

        with patch("httpx.AsyncClient.post", return_value=mock_response):
            result = await client.complete("Test prompt")
            assert result == "Test response"


class TestIdeaBreakdown:
    """Tests for breaking down ideas into tasks."""

    @pytest.mark.asyncio
    async def test_break_down_idea_simple(self) -> None:
        """Test breaking down a simple idea."""
        from datetime import datetime

        client = MockLLMClient(
            '[{"text": "Research options", "dependencies": []}, '
            '{"text": "Make decision", "dependencies": [0]}]'
        )

        idea = Idea(
            id=1,
            text="Choose a new laptop",
            location_name=None,
            coords=None,
            status=IdeaStatus.INBOX,
            created_at=datetime.now(),
        )

        tasks = await client.break_down_idea(idea, [])
        assert len(tasks) == 2
        assert tasks[0][0] == "Research options"
        assert tasks[1][0] == "Make decision"

    @pytest.mark.asyncio
    async def test_break_down_idea_with_existing_deps(self) -> None:
        """Test breaking down idea with existing task dependencies."""
        from datetime import datetime

        client = MockLLMClient('[{"text": "New task", "dependencies": ["existing:42"]}]')

        idea = Idea(
            id=1,
            text="Follow up on project",
            location_name=None,
            coords=None,
            status=IdeaStatus.INBOX,
            created_at=datetime.now(),
        )

        existing_task = Task(
            id=42,
            text="Existing task",
            source_idea_ids=[],
            status=TaskStatus.ACCEPTED,
            order=1,
            dependencies=[],
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        tasks = await client.break_down_idea(idea, [existing_task])
        assert len(tasks) == 1
        assert tasks[0][1] == [42]

    @pytest.mark.asyncio
    async def test_break_down_idea_with_location(self) -> None:
        """Test idea breakdown includes location context."""
        from datetime import datetime

        client = MockLLMClient('[{"text": "Buy milk", "dependencies": []}]')

        idea = Idea(
            id=1,
            text="Get groceries",
            location_name="supermarket",
            coords="40.7,-74.0",
            status=IdeaStatus.INBOX,
            created_at=datetime.now(),
        )

        tasks = await client.break_down_idea(idea, [])
        assert len(tasks) == 1

    @pytest.mark.asyncio
    async def test_break_down_idea_json_extraction(self) -> None:
        """Test JSON extraction from response with extra text."""
        from datetime import datetime

        # Response with extra text around JSON
        client = MockLLMClient(
            'Here are the tasks:\n[{"text": "Task 1", "dependencies": []}]\nDone!'
        )

        idea = Idea(
            id=1,
            text="Test idea",
            location_name=None,
            coords=None,
            status=IdeaStatus.INBOX,
            created_at=datetime.now(),
        )

        tasks = await client.break_down_idea(idea, [])
        assert len(tasks) == 1
        assert tasks[0][0] == "Task 1"

    @pytest.mark.asyncio
    async def test_break_down_idea_invalid_json(self) -> None:
        """Test error on invalid JSON response."""
        from datetime import datetime

        client = MockLLMClient("This is not valid JSON at all")

        idea = Idea(
            id=1,
            text="Test idea",
            location_name=None,
            coords=None,
            status=IdeaStatus.INBOX,
            created_at=datetime.now(),
        )

        with pytest.raises(ValueError, match="Could not parse"):
            await client.break_down_idea(idea, [])
