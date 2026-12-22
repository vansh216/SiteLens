from fastapi import APIRouter

router = APIRouter()


@router.get("/{site_id}")
async def get_knowledge_graph(site_id: str) -> dict:
    """Return Neo4j nodes and edges for a given site_id (placeholder)."""
    raise NotImplementedError("Graph endpoint will be implemented in Phase 2.")
