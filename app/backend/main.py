from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.backend.routes import router
from app.database.db import init_db
from app.database.seed import seed_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database when the application starts
    init_db()
    seed_database()

    yield

    # Application shutdown (nothing to clean up currently)


app = FastAPI(
    title="Banking Multi-Agent Assistant",
    lifespan=lifespan,
)

# API routes
app.include_router(router)

# Serve frontend files
frontend_path = Path(__file__).resolve().parent.parent / "frontend"

app.mount(
    "/",
    StaticFiles(directory=frontend_path, html=True),
    name="frontend",
)