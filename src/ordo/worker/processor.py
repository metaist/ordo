"""Process inbox ideas and generate tasks."""

import asyncio
import logging

from ordo.db.connection import get_db
from ordo.db.models import IdeaStatus, TaskStatus
from ordo.llm.client import get_llm_client

logger = logging.getLogger(__name__)


async def process_inbox() -> int:
    """Process all inbox ideas and generate tasks.

    Returns the number of ideas processed.
    """
    db = get_db()
    llm = get_llm_client()

    inbox_ideas = db.list_ideas(status=IdeaStatus.INBOX)
    if not inbox_ideas:
        logger.info("No inbox ideas to process")
        return 0

    # Get existing accepted tasks for context
    accepted_tasks = db.list_tasks(status=TaskStatus.ACCEPTED)

    processed_count = 0
    for idea in inbox_ideas:
        try:
            logger.info(f"Processing idea {idea.id}: {idea.text[:50]}...")

            # Generate task breakdown
            tasks = await llm.break_down_idea(idea, accepted_tasks)

            # Create proposed tasks
            for task_text, deps in tasks:
                db.create_task(
                    text=task_text,
                    source_idea_ids=[idea.id],
                    dependencies=deps,
                )

            # Mark idea as processed
            db.update_idea_status(idea.id, IdeaStatus.PROCESSED)
            processed_count += 1

        except Exception as e:
            logger.error(f"Error processing idea {idea.id}: {e}")
            continue

    logger.info(f"Processed {processed_count} ideas")
    return processed_count


async def run_worker_once() -> None:
    """Run the worker once (for cron job)."""
    count = await process_inbox()
    if count > 0:
        # TODO: Send push notification
        logger.info(f"Processed {count} ideas, notification pending")


def main() -> None:
    """Entry point for cron job."""
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_worker_once())


if __name__ == "__main__":  # pragma: no cover
    main()
