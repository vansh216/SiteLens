from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, compare, graph, ingest
from app.config import settings
from app.mcp_server import mcp

app = FastAPI(
    title="SiteLens — Website Intelligence Agent API",
    description="GraphRAG + MCP backend for crawling, querying, and comparing company websites.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest.router, prefix="/api/ingest", tags=["Ingest"])
app.include_router(chat.router, prefix="/api/chat", tags=["Chat"])
app.include_router(compare.router, prefix="/api/compare", tags=["Compare"])
app.include_router(graph.router, prefix="/api/graph", tags=["Graph"])

if hasattr(mcp, "sse_app"):
    app.mount("/mcp", mcp.sse_app())


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Basic health check endpoint."""
    return {"status": "ok"}
