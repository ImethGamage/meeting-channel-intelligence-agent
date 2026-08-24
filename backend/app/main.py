from fastapi import FastAPI
from contextlib import asynccontextmanager
from backend.app.routers.sources import router as sources_router
from backend.app.routers.review import router as review_router
from backend.app.routers.tracker import router as tracker_router
from backend.app.routers.qa import router as qa_router
from backend.app.routers.digest import router as digest_router
from backend.app.database import init_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize the tables on startup
    init_db()
    
    # Start background scheduler if not running unit tests
    import sys
    is_testing = "pytest" in sys.modules
    
    if not is_testing:
        from backend.app.scheduler import start_scheduler, stop_scheduler
        start_scheduler()
    
    yield
    
    # Stop background scheduler
    if not is_testing:
        from backend.app.scheduler import start_scheduler, stop_scheduler
        stop_scheduler()

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Meeting & Channel Intelligence Agent - Phase 2B",
    description="Backend with SQLite persistence, LLM extraction, evidence validation, review system, and tracker adapter.",
    version="2.0.0",
    lifespan=lifespan,
)

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register routers
app.include_router(sources_router, tags=["Ingestion"])
app.include_router(review_router, tags=["Review"])
app.include_router(tracker_router, tags=["Tracker"])
app.include_router(qa_router, tags=["QA"])
app.include_router(digest_router, tags=["Digest"])




if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=True)
