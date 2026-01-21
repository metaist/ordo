"""FastAPI application entry point."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ordo.api.auth import router as auth_router
from ordo.api.routes import router as api_router

# Resolve paths relative to this file
BASE_DIR = Path(__file__).resolve().parent.parent.parent
WEB_DIR = BASE_DIR / "web"

app = FastAPI(title="ordo", description="Just-in-Time Assistant", version="0.1.0")

app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
templates = Jinja2Templates(directory=WEB_DIR / "templates")

app.include_router(api_router, prefix="/api")
app.include_router(auth_router)


@app.get("/health")
async def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    """Capture page."""
    return templates.TemplateResponse(request, "index.html")


@app.get("/review", response_class=HTMLResponse)
async def review(request: Request) -> HTMLResponse:
    """Review proposed tasks page."""
    return templates.TemplateResponse(request, "review.html")


@app.get("/tasks", response_class=HTMLResponse)
async def tasks_page(request: Request) -> HTMLResponse:
    """Active tasks page."""
    return templates.TemplateResponse(request, "tasks.html")
