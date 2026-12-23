"""Neo4j GraphRAG store for merging extracted entities and querying site graphs."""

from __future__ import annotations

from neo4j import AsyncDriver, AsyncGraphDatabase

from app.config import settings
from app.schemas import GraphEdge, GraphExtractionResult, GraphNode, GraphResponse

ALLOWED_NODE_TYPES = {
    "Company",
    "Product",
    "Service",
    "Industry",
    "Customer",
    "Person",
    "Technology",
    "Location",
}

ALLOWED_RELATION_TYPES = {
    "OFFERS",
    "SERVES",
    "COMPETES_WITH",
    "LED_BY",
    "USES",
    "LOCATED_IN",
}


def _get_driver() -> AsyncDriver:
    """Create an async Neo4j driver from settings."""
    return AsyncGraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )


def _node_id(site_id: str, node_type: str, name: str) -> str:
    """Create a stable graph node identifier scoped to a site_id."""
    return f"{site_id}:{node_type}:{name.strip().lower()}"


async def upsert_graph(site_id: str, extraction: GraphExtractionResult) -> tuple[int, int]:
    """MERGE extracted entities and relationships into Neo4j with source_url on each item."""
    if not extraction.entities and not extraction.relationships:
        return 0, 0

    driver = _get_driver()
    nodes_merged = 0
    rels_merged = 0

    try:
        async with driver.session() as session:
            for entity in extraction.entities:
                if entity.type not in ALLOWED_NODE_TYPES:
                    continue
                cypher = (
                    f"MERGE (n:`{entity.type}` {{name: $name, site_id: $site_id}}) "
                    "SET n.source_url = $source_url, n.node_type = $node_type"
                )
                await session.run(
                    cypher,
                    name=entity.name.strip(),
                    site_id=site_id,
                    source_url=entity.source_url,
                    node_type=entity.type,
                )
                nodes_merged += 1

            for rel in extraction.relationships:
                if (
                    rel.source_type not in ALLOWED_NODE_TYPES
                    or rel.target_type not in ALLOWED_NODE_TYPES
                    or rel.relation not in ALLOWED_RELATION_TYPES
                ):
                    continue
                cypher = (
                    f"MERGE (a:`{rel.source_type}` {{name: $source_name, site_id: $site_id}}) "
                    "ON CREATE SET a.source_url = $source_url, a.node_type = $source_type "
                    f"MERGE (b:`{rel.target_type}` {{name: $target_name, site_id: $site_id}}) "
                    "ON CREATE SET b.source_url = $source_url, b.node_type = $target_type "
                    f"MERGE (a)-[r:`{rel.relation}` {{site_id: $site_id}}]->(b) "
                    "SET r.source_url = $source_url"
                )
                await session.run(
                    cypher,
                    source_name=rel.source.strip(),
                    target_name=rel.target.strip(),
                    source_type=rel.source_type,
                    target_type=rel.target_type,
                    site_id=site_id,
                    source_url=rel.source_url,
                )
                rels_merged += 1
    finally:
        await driver.close()

    return nodes_merged, rels_merged


async def get_site_graph(site_id: str) -> GraphResponse:
    """Fetch all nodes and edges for a site_id from Neo4j."""
    driver = _get_driver()
    nodes_map: dict[str, GraphNode] = {}
    edges: list[GraphEdge] = []

    try:
        async with driver.session() as session:
            node_result = await session.run(
                "MATCH (n {site_id: $site_id}) "
                "RETURN n.name AS name, COALESCE(n.node_type, labels(n)[0]) AS type, "
                "COALESCE(n.source_url, '') AS source_url",
                site_id=site_id,
            )
            async for record in node_result:
                name = str(record["name"])
                node_type = str(record["type"])
                nid = _node_id(site_id, node_type, name)
                nodes_map[nid] = GraphNode(
                    id=nid,
                    label=name,
                    type=node_type,
                    source_url=str(record["source_url"]),
                )

            edge_result = await session.run(
                "MATCH (a {site_id: $site_id})-[r {site_id: $site_id}]->(b {site_id: $site_id}) "
                "RETURN a.name AS source_name, COALESCE(a.node_type, labels(a)[0]) AS source_type, "
                "type(r) AS relation, "
                "b.name AS target_name, COALESCE(b.node_type, labels(b)[0]) AS target_type, "
                "COALESCE(r.source_url, '') AS source_url",
                site_id=site_id,
            )
            async for record in edge_result:
                src_id = _node_id(site_id, str(record["source_type"]), str(record["source_name"]))
                tgt_id = _node_id(site_id, str(record["target_type"]), str(record["target_name"]))
                edges.append(
                    GraphEdge(
                        source=src_id,
                        target=tgt_id,
                        relation=str(record["relation"]),
                        source_url=str(record["source_url"]),
                    )
                )
    finally:
        await driver.close()

    return GraphResponse(site_id=site_id, nodes=list(nodes_map.values()), edges=edges)


async def get_graph_facts(site_id: str, limit: int = 20) -> list[str]:
    """Return human-readable relationship triples from Neo4j for GraphRAG context."""
    driver = _get_driver()
    facts: list[str] = []

    try:
        async with driver.session() as session:
            result = await session.run(
                "MATCH (a {site_id: $site_id})-[r {site_id: $site_id}]->(b {site_id: $site_id}) "
                "RETURN a.name AS source, type(r) AS relation, b.name AS target, "
                "COALESCE(r.source_url, '') AS source_url "
                "LIMIT $limit",
                site_id=site_id,
                limit=limit,
            )
            async for record in result:
                facts.append(
                    f"{record['source']} {record['relation']} {record['target']} "
                    f"(source: {record['source_url']})"
                )
    finally:
        await driver.close()

    return facts


async def get_shared_graph_insights(site_ids: list[str], limit: int = 15) -> list[str]:
    """Find shared entities (industries, technologies, products, competitors) across site_ids."""
    if len(site_ids) < 2:
        return []

    driver = _get_driver()
    insights: list[str] = []

    try:
        async with driver.session() as session:
            result = await session.run(
                """
                MATCH (n)
                WHERE n.site_id IN $site_ids
                WITH toLower(n.name) AS norm_name,
                     head(collect(n.name)) AS display_name,
                     COALESCE(head(collect(n.node_type)), head(labels(n))) AS node_type,
                     collect(DISTINCT n.site_id) AS sites
                WHERE size(sites) > 1
                RETURN display_name, node_type, sites
                LIMIT $limit
                """,
                site_ids=site_ids,
                limit=limit,
            )
            async for record in result:
                sites_str = ", ".join(record["sites"])
                insights.append(
                    f"Shared {record['node_type']}: {record['display_name']} (present in: {sites_str})"
                )
    finally:
        await driver.close()

    return insights
