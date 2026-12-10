
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.backend.routes import router
from app.database.db import init_db
from app.database.seed import seed_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database
    init_db()
    seed_database()

    yield


app = FastAPI(
    title="Banking Multi-Agent Assistant",
    lifespan=lifespan,
)

# Register API routes
app.include_router(router)

# Frontend directory
frontend_path = Path(__file__).resolve().parent.parent / "frontend"

# Serve frontend
app.mount(
    "/",
    StaticFiles(directory=frontend_path, html=True),
    name="frontend",
)
