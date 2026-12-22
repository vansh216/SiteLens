from pydantic import BaseModel, HttpUrl


class IngestRequest(BaseModel):
    url: HttpUrl
    max_pages: int = 15


class IngestResponse(BaseModel):
    site_id: str
    url: str
    pages_crawled: int
    chunks_stored: int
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
