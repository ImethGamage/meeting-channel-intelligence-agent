from fastapi import FastAPI
from backend.app.routers.sources import router as sources_router

app = FastAPI(
    title="Meeting & Channel Intelligence Agent - Phase 1",
    description="Minimal backend for transcript ingestion and compliance consent gate",
    version="1.0.0",
)

# Register routers
app.include_router(sources_router, tags=["Ingestion"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=True)
