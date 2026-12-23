"""Knowledge graph API endpoint backed by Neo4j."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import GraphResponse
from app.services.graph_store import get_site_graph

router = APIRouter()


@router.get("/{site_id}", response_model=GraphResponse)
async def get_knowledge_graph(site_id: str) -> GraphResponse:
    """Return Neo4j nodes and edges for a given site_id."""
    try:
        return await get_site_graph(site_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to query Neo4j graph: {exc}") from exc
