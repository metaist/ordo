"""Database connection and operations."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from ordo.db.models import (
    SCHEMA,
    Idea,
    IdeaStatus,
    Task,
    TaskStatus,
    User,
)

# Default database path (can be overridden via environment variable)
DEFAULT_DB_PATH = Path("data/ordo.db")

_db_instance: "Database | None" = None


def get_db() -> "Database":
    """Get the database instance (singleton)."""
    global _db_instance
    if _db_instance is None:
        _db_instance = Database(DEFAULT_DB_PATH)
    return _db_instance


def set_db_path(path: Path) -> None:
    """Set the database path (call before first get_db())."""
    global _db_instance, DEFAULT_DB_PATH
    DEFAULT_DB_PATH = path
    _db_instance = None


class Database:
    """SQLite database wrapper."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        """Initialize database schema."""
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        """Close the database connection."""
        self.conn.close()

    # --- Ideas ---

    def create_idea(
        self,
        text: str,
        location_name: str | None = None,
        coords: str | None = None,
    ) -> Idea:
        """Create a new idea."""
        cursor = self.conn.execute(
            """
            INSERT INTO ideas (text, location_name, coords, status)
            VALUES (?, ?, ?, ?)
            """,
            (text, location_name, coords, IdeaStatus.INBOX.value),
        )
        self.conn.commit()
        return self.get_idea(cursor.lastrowid)  # type: ignore

    def get_idea(self, idea_id: int) -> Idea | None:
        """Get an idea by ID."""
        row = self.conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
        if not row:
            return None
        return self._row_to_idea(row)

    def list_ideas(self, status: IdeaStatus | None = None) -> list[Idea]:
        """List ideas, optionally filtered by status."""
        if status:
            rows = self.conn.execute(
                "SELECT * FROM ideas WHERE status = ? ORDER BY created_at DESC",
                (status.value,),
            ).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM ideas ORDER BY created_at DESC").fetchall()
        return [self._row_to_idea(row) for row in rows]

    def update_idea_status(self, idea_id: int, status: IdeaStatus) -> Idea | None:
        """Update an idea's status."""
        self.conn.execute(
            "UPDATE ideas SET status = ? WHERE id = ?",
            (status.value, idea_id),
        )
        self.conn.commit()
        return self.get_idea(idea_id)

    def delete_idea(self, idea_id: int) -> None:
        """Delete an idea."""
        self.conn.execute("DELETE FROM ideas WHERE id = ?", (idea_id,))
        self.conn.commit()

    def _row_to_idea(self, row: sqlite3.Row) -> Idea:
        """Convert a database row to an Idea."""
        return Idea(
            id=row["id"],
            text=row["text"],
            location_name=row["location_name"],
            coords=row["coords"],
            status=IdeaStatus(row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    # --- Tasks ---

    def create_task(
        self,
        text: str,
        source_idea_ids: list[int],
        dependencies: list[int] | None = None,
        order: int | None = None,
    ) -> Task:
        """Create a new task."""
        cursor = self.conn.execute(
            """
            INSERT INTO tasks (text, source_idea_ids, dependencies, "order", status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                text,
                json.dumps(source_idea_ids),
                json.dumps(dependencies or []),
                order,
                TaskStatus.PROPOSED.value,
            ),
        )
        self.conn.commit()
        return self.get_task(cursor.lastrowid)  # type: ignore

    def get_task(self, task_id: int) -> Task | None:
        """Get a task by ID."""
        row = self.conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            return None
        return self._row_to_task(row)

    def list_tasks(self, status: TaskStatus | None = None) -> list[Task]:
        """List tasks, optionally filtered by status."""
        if status:
            rows = self.conn.execute(
                'SELECT * FROM tasks WHERE status = ? ORDER BY "order", created_at DESC',
                (status.value,),
            ).fetchall()
        else:
            rows = self.conn.execute(
                'SELECT * FROM tasks ORDER BY "order", created_at DESC'
            ).fetchall()
        return [self._row_to_task(row) for row in rows]

    def update_task_status(self, task_id: int, status: TaskStatus) -> Task | None:
        """Update a task's status."""
        self.conn.execute(
            "UPDATE tasks SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status.value, task_id),
        )
        self.conn.commit()
        return self.get_task(task_id)

    def _row_to_task(self, row: sqlite3.Row) -> Task:
        """Convert a database row to a Task."""
        return Task(
            id=row["id"],
            text=row["text"],
            source_idea_ids=json.loads(row["source_idea_ids"]),
            status=TaskStatus(row["status"]),
            order=row["order"],
            dependencies=json.loads(row["dependencies"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    # --- Users & Auth ---

    def get_or_create_user(self, email: str, google_id: str | None = None) -> User:
        """Get or create a user by email."""
        row = self.conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if row:
            return User(
                id=row["id"],
                email=row["email"],
                google_id=row["google_id"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )

        self.conn.execute(
            "INSERT INTO users (email, google_id) VALUES (?, ?)",
            (email, google_id),
        )
        self.conn.commit()
        return self.get_or_create_user(email)

    def create_api_token(self, user_id: int, token_hash: str, name: str) -> None:
        """Create an API token."""
        self.conn.execute(
            "INSERT INTO api_tokens (user_id, token_hash, name) VALUES (?, ?, ?)",
            (user_id, token_hash, name),
        )
        self.conn.commit()

    def verify_api_token(self, token_hash: str) -> int | None:
        """Verify an API token and return the user_id if valid."""
        row = self.conn.execute(
            "SELECT user_id FROM api_tokens WHERE token_hash = ?", (token_hash,)
        ).fetchone()
        return row["user_id"] if row else None
