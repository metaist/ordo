"""LLM client for breaking down ideas into tasks."""

import json
import os
from abc import ABC, abstractmethod

from ordo.db.models import Idea, Task

# Prompt for breaking down ideas into tasks
BREAKDOWN_PROMPT = """You are a task planning assistant. Given an idea and the user's existing \
accepted tasks, break down the idea into concrete, actionable tasks.

Consider:
1. What steps are needed to accomplish this idea?
2. Are there dependencies between tasks?
3. How do these new tasks relate to existing tasks?
4. Keep tasks atomic and actionable (something that can be done in one sitting)

Existing accepted tasks:
{existing_tasks}

New idea to break down:
{idea_text}

Location context (if relevant): {location}

Respond with a JSON array of tasks. Each task has:
- "text": description of the task
- "dependencies": array of indices (0-based) of other NEW tasks this depends on, \
or existing task IDs prefixed with "existing:"

Example response:
[
  {{"text": "Research options for X", "dependencies": []}},
  {{"text": "Compare prices", "dependencies": [0]}},
  {{"text": "Make final decision", "dependencies": [1, "existing:42"]}}
]

If this idea is actually a single task (no breakdown needed), return a single-item array.
If this idea is too vague to break down, return tasks that would help clarify it \
(e.g., "Define what success looks like for X").

JSON response:"""


class LLMClient(ABC):
    """Abstract base class for LLM clients."""

    @abstractmethod
    async def complete(self, prompt: str) -> str:  # pragma: no cover
        """Send a prompt and get a completion."""
        ...

    async def break_down_idea(
        self, idea: Idea, existing_tasks: list[Task]
    ) -> list[tuple[str, list[int]]]:
        """Break down an idea into tasks.

        Returns list of (task_text, dependency_ids).
        """
        existing_tasks_text = "\n".join(f"- [{t.id}] {t.text}" for t in existing_tasks) or "(none)"

        location = idea.location_name or idea.coords or "(not specified)"

        prompt = BREAKDOWN_PROMPT.format(
            existing_tasks=existing_tasks_text,
            idea_text=idea.text,
            location=location,
        )

        response = await self.complete(prompt)

        # Parse JSON response
        try:
            tasks_data = json.loads(response)
        except json.JSONDecodeError:
            # Try to extract JSON from response
            start = response.find("[")
            end = response.rfind("]") + 1
            if start >= 0 and end > start:
                tasks_data = json.loads(response[start:end])
            else:
                raise ValueError(f"Could not parse LLM response: {response}")

        # Convert to our format
        result: list[tuple[str, list[int]]] = []
        for task in tasks_data:
            text = task["text"]
            deps: list[int] = []
            for dep in task.get("dependencies", []):
                if isinstance(dep, int):
                    # Reference to another new task - will be resolved after creation
                    pass
                elif isinstance(dep, str) and dep.startswith("existing:"):
                    deps.append(int(dep.split(":")[1]))
            result.append((text, deps))

        return result


class OpenRouterClient(LLMClient):
    """OpenRouter API client."""

    def __init__(self, api_key: str, model: str = "anthropic/claude-sonnet-4") -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = "https://openrouter.ai/api/v1"

    async def complete(self, prompt: str) -> str:
        """Send a prompt to OpenRouter."""
        import httpx

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=60.0,
            )
            response.raise_for_status()
            result: str = response.json()["choices"][0]["message"]["content"]
            return result


class AnthropicClient(LLMClient):
    """Anthropic API client."""

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514") -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = "https://api.anthropic.com/v1"

    async def complete(self, prompt: str) -> str:
        """Send a prompt to Anthropic."""
        import httpx

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/messages",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "max_tokens": 4096,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=60.0,
            )
            response.raise_for_status()
            result: str = response.json()["content"][0]["text"]
            return result


class OpenAIClient(LLMClient):
    """OpenAI API client."""

    def __init__(self, api_key: str, model: str = "gpt-4o") -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = "https://api.openai.com/v1"

    async def complete(self, prompt: str) -> str:
        """Send a prompt to OpenAI."""
        import httpx

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=60.0,
            )
            response.raise_for_status()
            result: str = response.json()["choices"][0]["message"]["content"]
            return result


_llm_client: LLMClient | None = None


def get_llm_client() -> LLMClient:
    """Get the configured LLM client."""
    global _llm_client
    if _llm_client is not None:
        return _llm_client

    # Try providers in order of preference
    if api_key := os.environ.get("OPENROUTER_API_KEY"):
        model = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-sonnet-4")
        _llm_client = OpenRouterClient(api_key, model)
    elif api_key := os.environ.get("ANTHROPIC_API_KEY"):
        model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
        _llm_client = AnthropicClient(api_key, model)
    elif api_key := os.environ.get("OPENAI_API_KEY"):
        model = os.environ.get("OPENAI_MODEL", "gpt-4o")
        _llm_client = OpenAIClient(api_key, model)
    else:
        raise RuntimeError(
            "No LLM API key configured. "
            "Set OPENROUTER_API_KEY, ANTHROPIC_API_KEY, or OPENAI_API_KEY"
        )

    return _llm_client


def set_llm_client(client: LLMClient) -> None:
    """Set the LLM client (for testing)."""
    global _llm_client
    _llm_client = client
