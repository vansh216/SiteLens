from typing import Literal

from pydantic import BaseModel, HttpUrl

NodeType = Literal[
    "Company",
    "Product",
    "Service",
    "Industry",
    "Customer",
    "Person",
    "Technology",
    "Location",
]

RelationType = Literal[
    "OFFERS",
    "SERVES",
    "COMPETES_WITH",
    "LED_BY",
    "USES",
    "LOCATED_IN",
]


class IngestRequest(BaseModel):
    url: HttpUrl
    max_pages: int = 15


class IngestResponse(BaseModel):
    site_id: str
    url: str
    pages_crawled: int
    chunks_stored: int
    entities_extracted: int = 0
    relationships_extracted: int = 0
    status: str


class ChatRequest(BaseModel):
    site_id: str
    question: str


class Citation(BaseModel):
    page_url: str
    title: str | None = None
    snippet: str | None = None


class ChatResponse(BaseModel):
    site_id: str
    answer: str
    citations: list[Citation] = []


class CompareRequest(BaseModel):
    site_ids: list[str]
    aspects: list[str] = ["products", "target_customers", "pricing", "tech_stack"]


class CompareResponse(BaseModel):
    site_ids: list[str]
    comparison_markdown: str
    shared_graph_insights: list[str] = []


class ExtractedEntity(BaseModel):
    name: str
    type: NodeType
    source_url: str


class ExtractedRelationship(BaseModel):
    source: str
    source_type: NodeType
    relation: RelationType
    target: str
    target_type: NodeType
    source_url: str


class GraphExtractionResult(BaseModel):
    entities: list[ExtractedEntity] = []
    relationships: list[ExtractedRelationship] = []


class GraphNode(BaseModel):
    id: str
    label: str
    type: str
    source_url: str


class GraphEdge(BaseModel):
    source: str
    target: str
    relation: str
    source_url: str


class GraphResponse(BaseModel):
    site_id: str
    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []


class CompanyProfile(BaseModel):
    site_id: str
    url: str
    company_name: str
    summary: str
    products: list[str] = []
    target_customers: list[str] = []
    pricing: str = "Not specified on site"
    tech_stack: list[str] = []
    locations: list[str] = []
    key_people: list[str] = []
    source_urls: list[str] = []
