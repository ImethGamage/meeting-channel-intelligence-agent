from fastapi import FastAPI
from contextlib import asynccontextmanager
from backend.app.routers.sources import router as sources_router
from backend.app.routers.review import router as review_router
from backend.app.routers.tracker import router as tracker_router
from backend.app.database import init_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize the tables on startup
    init_db()
    yield

app = FastAPI(
    title="Meeting & Channel Intelligence Agent - Phase 2B",
    description="Backend with SQLite persistence, LLM extraction, evidence validation, review system, and tracker adapter.",
    version="2.0.0",
    lifespan=lifespan,
)

# Register routers
app.include_router(sources_router, tags=["Ingestion"])
app.include_router(review_router, tags=["Review"])
app.include_router(tracker_router, tags=["Tracker"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=True)
