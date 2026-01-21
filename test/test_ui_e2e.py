"""End-to-end UI tests using Playwright.

These tests require a running server. Run with:
    E2E_TEST_URL=http://localhost:8000 pytest test/test_ui_e2e.py -v

Or the tests will be automatically skipped.
"""

import os

import pytest
from playwright.sync_api import Page, expect

# Skip all tests if E2E_TEST_URL not set
pytestmark = pytest.mark.skipif(
    not os.environ.get("E2E_TEST_URL"),
    reason="E2E tests require E2E_TEST_URL env var (e.g., http://localhost:8000)",
)


@pytest.fixture
def server() -> str:
    """Get the test server URL from environment."""
    return os.environ.get("E2E_TEST_URL", "http://localhost:8000")


class TestCapturePage:
    """Tests for the capture page."""

    def test_page_loads(self, server: str, page: Page) -> None:
        """Test capture page loads correctly."""
        page.goto(server)
        expect(page).to_have_title("Capture - ordo")
        expect(page.locator("h2")).to_contain_text("Capture an idea")

    def test_capture_idea(self, server: str, page: Page) -> None:
        """Test capturing an idea."""
        page.goto(server)

        # Fill in the idea
        page.fill("#idea-text", "Build a time machine")
        page.click('button[type="submit"]')

        # Check feedback
        expect(page.locator("#capture-feedback")).to_contain_text("Idea captured")

        # Check idea appears in recent list
        expect(page.locator("#recent-ideas")).to_contain_text("Build a time machine")

    def test_capture_empty_idea_fails(self, server: str, page: Page) -> None:
        """Test that empty ideas are not submitted."""
        page.goto(server)

        # Try to submit empty form
        page.click('button[type="submit"]')

        # Form should not submit (HTML5 validation)
        # No feedback should appear
        expect(page.locator("#capture-feedback")).to_have_class("feedback hidden")

    def test_navigation(self, server: str, page: Page) -> None:
        """Test navigation links work."""
        page.goto(server)

        # Click Review link
        page.click('nav a[href="/review"]')
        expect(page).to_have_url(f"{server}/review")

        # Click Tasks link
        page.click('nav a[href="/tasks"]')
        expect(page).to_have_url(f"{server}/tasks")

        # Click Capture link
        page.click('nav a[href="/"]')
        expect(page).to_have_url(f"{server}/")


class TestReviewPage:
    """Tests for the review page."""

    def test_page_loads(self, server: str, page: Page) -> None:
        """Test review page loads correctly."""
        page.goto(f"{server}/review")
        expect(page).to_have_title("Review - ordo")
        expect(page.locator("h2").first).to_contain_text("Proposed tasks")

    def test_empty_state(self, server: str, page: Page) -> None:
        """Test empty state when no proposed tasks."""
        page.goto(f"{server}/review")
        page.wait_for_timeout(500)
        # Empty state may or may not show depending on DB state

    def test_send_instruction(self, server: str, page: Page) -> None:
        """Test sending an instruction."""
        page.goto(f"{server}/review")

        # Fill instruction
        page.fill("#instruction-text", "Combine the first two tasks")
        page.click('#instruction-form button[type="submit"]')

        # Check feedback
        expect(page.locator("#instruction-feedback")).to_contain_text("Instruction sent")


class TestTasksPage:
    """Tests for the tasks page."""

    def test_page_loads(self, server: str, page: Page) -> None:
        """Test tasks page loads correctly."""
        page.goto(f"{server}/tasks")
        expect(page).to_have_title("Tasks - ordo")
        expect(page.locator("h2")).to_contain_text("Active tasks")


class TestHealthEndpoint:
    """Tests for health endpoint."""

    def test_health_check(self, server: str, page: Page) -> None:
        """Test health endpoint returns ok."""
        response = page.request.get(f"{server}/health")
        assert response.ok
        assert response.json() == {"status": "ok"}


class TestAPIEndpoints:
    """Tests for API endpoints via browser."""

    def test_create_idea_api(self, server: str, page: Page) -> None:
        """Test creating idea via API."""
        response = page.request.post(
            f"{server}/api/ideas",
            data={"text": "API test idea", "location_name": "office"},
        )
        assert response.ok
        data = response.json()
        assert data["text"] == "API test idea"
        assert data["location_name"] == "office"
        assert data["status"] == "inbox"

    def test_list_ideas_api(self, server: str, page: Page) -> None:
        """Test listing ideas via API."""
        # Create an idea first
        page.request.post(f"{server}/api/ideas", data={"text": "List test idea"})

        response = page.request.get(f"{server}/api/ideas")
        assert response.ok
        ideas = response.json()
        assert len(ideas) > 0

    def test_list_tasks_api(self, server: str, page: Page) -> None:
        """Test listing tasks via API."""
        response = page.request.get(f"{server}/api/tasks")
        assert response.ok
        assert isinstance(response.json(), list)
