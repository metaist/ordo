"""Database models and schema."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class IdeaStatus(Enum):
    """Status of an idea in the processing pipeline."""

    INBOX = "inbox"  # newly captured, awaiting processing
    PROCESSED = "processed"  # AI has generated tasks
    ARCHIVED = "archived"  # no longer active


class TaskStatus(Enum):
    """Status of a task."""

    PROPOSED = "proposed"  # AI-generated, awaiting review
    ACCEPTED = "accepted"  # human accepted, in active queue
    DONE = "done"  # completed
    REJECTED = "rejected"  # human rejected


@dataclass
class Idea:
    """A captured idea."""

    id: int
    text: str
    location_name: str | None
    coords: str | None  # "lat,lon" format
    status: IdeaStatus
    created_at: datetime


@dataclass
class Task:
    """A task derived from one or more ideas."""

    id: int
    text: str
    source_idea_ids: list[int]  # ideas this task came from
    status: TaskStatus
    order: int | None  # position in queue (for accepted tasks)
    dependencies: list[int]  # task IDs that must complete first
    created_at: datetime
    updated_at: datetime


@dataclass
class User:
    """A user of the system."""

    id: int
    email: str
    google_id: str | None
    created_at: datetime


@dataclass
class ApiToken:
    """An API token for programmatic access."""

    id: int
    user_id: int
    token_hash: str
    name: str
    created_at: datetime


# SQL schema for SQLite
SCHEMA = """
CREATE TABLE IF NOT EXISTS ideas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    location_name TEXT,
    coords TEXT,
    status TEXT NOT NULL DEFAULT 'inbox',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    source_idea_ids TEXT NOT NULL DEFAULT '[]',  -- JSON array
    status TEXT NOT NULL DEFAULT 'proposed',
    "order" INTEGER,
    dependencies TEXT NOT NULL DEFAULT '[]',  -- JSON array
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    google_id TEXT UNIQUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS api_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    token_hash TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ideas_status ON ideas(status);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_api_tokens_hash ON api_tokens(token_hash);
"""
