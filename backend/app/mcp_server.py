"""FastMCP server exposing SiteLens website intelligence tools to any MCP client."""

from __future__ import annotations

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # mcp < 2.0
    from mcp.server.fastmcp import FastMCP

from app.api.chat import chat_with_website
from app.api.ingest import ingest_website as api_ingest_website
from app.schemas import ChatRequest, IngestRequest
from app.services.comparer import compare_sites
from app.services.graph_store import get_site_graph
from app.services.profile_store import get_company_profile as load_company_profile

mcp = FastMCP("SiteLens")


@mcp.tool()
async def ingest_website(url: str, max_pages: int = 15) -> dict:
    """Crawl and index a company website into Qdrant, Neo4j, and Redis, returning site_id."""
    result = await api_ingest_website(IngestRequest(url=url, max_pages=max_pages))
    return result.model_dump()


@mcp.tool()
async def ask_website(site_id: str, question: str) -> dict:
    """Answer a question about an ingested website with source-grounded citations."""
    result = await chat_with_website(ChatRequest(site_id=site_id, question=question))
    return result.model_dump()


@mcp.tool()
async def get_company_profile(site_id: str) -> dict:
    """Return the cached structured JSON company profile for a given site_id."""
    profile = await load_company_profile(site_id)
    if profile is None:
        return {"error": f"No profile found for site_id '{site_id}'. Run ingest_website first."}
    return profile.model_dump()


@mcp.tool()
async def compare_websites(
    site_ids: list[str],
    aspects: list[str] | None = None,
) -> dict:
    """Compare 2 to 5 ingested websites side-by-side across key business aspects."""
    result = await compare_sites(site_ids=site_ids, aspects=aspects)
    return result.model_dump()


@mcp.tool()
async def get_knowledge_graph(site_id: str) -> dict:
    """Return Neo4j knowledge graph nodes and edges for a given site_id."""
    graph = await get_site_graph(site_id)
    return graph.model_dump()


if __name__ == "__main__":
    mcp.run()
