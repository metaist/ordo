"""REST API endpoints."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ordo.db.connection import get_db
from ordo.db.models import IdeaStatus, TaskStatus

router = APIRouter()


class IdeaCreate(BaseModel):
    """Request body for creating an idea."""

    text: str
    location_name: str | None = None
    coords: str | None = None  # "lat,lon" format


class IdeaResponse(BaseModel):
    """Response body for an idea."""

    id: int
    text: str
    location_name: str | None
    coords: str | None
    status: str
    created_at: str


class TaskResponse(BaseModel):
    """Response body for a task."""

    id: int
    text: str
    source_idea_ids: list[int]
    status: str
    order: int | None
    dependencies: list[int]
    created_at: str
    updated_at: str


@router.post("/ideas", response_model=IdeaResponse)
async def create_idea(idea: IdeaCreate) -> IdeaResponse:
    """Capture a new idea."""
    db = get_db()
    new_idea = db.create_idea(
        text=idea.text,
        location_name=idea.location_name,
        coords=idea.coords,
    )
    return IdeaResponse(
        id=new_idea.id,
        text=new_idea.text,
        location_name=new_idea.location_name,
        coords=new_idea.coords,
        status=new_idea.status.value,
        created_at=new_idea.created_at.isoformat(),
    )


@router.get("/ideas/{idea_id}", response_model=IdeaResponse)
async def get_idea(idea_id: int) -> IdeaResponse:
    """Get an idea by ID."""
    db = get_db()
    idea = db.get_idea(idea_id)
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")
    return IdeaResponse(
        id=idea.id,
        text=idea.text,
        location_name=idea.location_name,
        coords=idea.coords,
        status=idea.status.value,
        created_at=idea.created_at.isoformat(),
    )


@router.get("/ideas", response_model=list[IdeaResponse])
async def list_ideas(status: str | None = None) -> list[IdeaResponse]:
    """List ideas, optionally filtered by status."""
    db = get_db()
    ideas = db.list_ideas(status=IdeaStatus(status) if status else None)
    return [
        IdeaResponse(
            id=idea.id,
            text=idea.text,
            location_name=idea.location_name,
            coords=idea.coords,
            status=idea.status.value,
            created_at=idea.created_at.isoformat(),
        )
        for idea in ideas
    ]


@router.delete("/ideas/{idea_id}")
async def delete_idea(idea_id: int) -> dict[str, str]:
    """Delete an idea."""
    db = get_db()
    idea = db.get_idea(idea_id)
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")
    db.delete_idea(idea_id)
    return {"status": "deleted"}


@router.get("/tasks", response_model=list[TaskResponse])
async def list_tasks(status: str | None = None) -> list[TaskResponse]:
    """List tasks, optionally filtered by status."""
    db = get_db()
    tasks = db.list_tasks(status=TaskStatus(status) if status else None)
    return [
        TaskResponse(
            id=task.id,
            text=task.text,
            source_idea_ids=task.source_idea_ids,
            status=task.status.value,
            order=task.order,
            dependencies=task.dependencies,
            created_at=task.created_at.isoformat(),
            updated_at=task.updated_at.isoformat(),
        )
        for task in tasks
    ]


@router.patch("/tasks/{task_id}/accept")
async def accept_task(task_id: int) -> TaskResponse:
    """Accept a proposed task."""
    db = get_db()
    task = db.update_task_status(task_id, TaskStatus.ACCEPTED)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskResponse(
        id=task.id,
        text=task.text,
        source_idea_ids=task.source_idea_ids,
        status=task.status.value,
        order=task.order,
        dependencies=task.dependencies,
        created_at=task.created_at.isoformat(),
        updated_at=task.updated_at.isoformat(),
    )


@router.patch("/tasks/{task_id}/reject")
async def reject_task(task_id: int) -> TaskResponse:
    """Reject a proposed task."""
    db = get_db()
    task = db.update_task_status(task_id, TaskStatus.REJECTED)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskResponse(
        id=task.id,
        text=task.text,
        source_idea_ids=task.source_idea_ids,
        status=task.status.value,
        order=task.order,
        dependencies=task.dependencies,
        created_at=task.created_at.isoformat(),
        updated_at=task.updated_at.isoformat(),
    )


@router.patch("/tasks/{task_id}/done")
async def complete_task(task_id: int) -> TaskResponse:
    """Mark a task as done."""
    db = get_db()
    task = db.update_task_status(task_id, TaskStatus.DONE)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskResponse(
        id=task.id,
        text=task.text,
        source_idea_ids=task.source_idea_ids,
        status=task.status.value,
        order=task.order,
        dependencies=task.dependencies,
        created_at=task.created_at.isoformat(),
        updated_at=task.updated_at.isoformat(),
    )


class InstructionRequest(BaseModel):
    """Request body for task instructions."""

    instruction: str


@router.post("/tasks/instruct")
async def instruct_tasks(request: InstructionRequest) -> dict[str, str]:
    """Send an instruction to modify proposed tasks.

    This queues the instruction for the next worker run.
    """
    # TODO: Store instruction and process in worker
    # For now, just acknowledge receipt
    db = get_db()
    # Create a special "instruction" idea that the worker will process
    db.create_idea(
        text=f"[INSTRUCTION] {request.instruction}",
        location_name=None,
        coords=None,
    )
    return {"status": "queued", "message": "Instruction will be processed shortly"}
