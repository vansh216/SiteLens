# Website Intelligence Agent — Project Brief

**Product Name:** SiteLens (Website / Company Intelligence Agent)  
**Goal:** A GraphRAG + MCP chatbot that crawls any company website, answers questions with source-grounded citations, visualizes the company's knowledge graph, compares 2–5 companies side-by-side, and exposes its tools via an MCP server.

---

## 1. Tech Stack

| Layer | Choice | Notes |
| --- | --- | --- |
| **Frontend** | Next.js (App Router), Tailwind CSS, shadcn/ui | `react-force-graph` for `/graph` visualization |
| **Backend** | FastAPI (Python 3.11+, async), Pydantic | Auto OpenAPI docs at `/docs` |
| **LLM** | Gemini API | Flash for chat & extraction; Pro (optional) for final comparison |
| **Embeddings** | Gemini embedding model | Fallback: local BGE model if rate-limited |
| **Crawling** | Crawl4AI | Clean Markdown output, handles JS-rendered sites |
| **Vector DB** | Qdrant (Docker) | Metadata filtering by `site_id` & `page_url` |
| **Graph DB** | Neo4j (Docker or AuraDB free) | Cypher queries for entity/relationship GraphRAG |
| **Orchestration** | LangGraph + plain Python retrieval | Multi-step compare flow |
| **Reranker** | `bge-reranker` | Reranks merged vector + graph context |
| **MCP** | Official Python MCP SDK (`FastMCP`) | Mounted next to FastAPI |
| **Cache / Profiles** | SQLite (or Postgres) | Caches crawled pages & JSON profiles to protect Gemini quota |
| **Evaluation** | RAGAS / 20–30 question test set | Measures faithfulness, correctness, citation accuracy |

---

## 2. Knowledge Graph Design (Neo4j)

- **Node Types:** `Company`, `Product`, `Service`, `Industry`, `Customer`, `Person`, `Technology`, `Location`
- **Relationships:**
  - `OFFERS` (`Company` → `Product` / `Service`)
  - `SERVES` (`Company` → `Industry` / `Customer`)
  - `COMPETES_WITH` (`Company` → `Company`)
  - `LED_BY` (`Company` → `Person`)
  - `USES` (`Company` → `Technology`)
  - `LOCATED_IN` (`Company` → `Location`)
- **Rule:** Every node and relationship must store a `source_url` property so graph answers can also be cited.

---

## 3. MCP Tools to Expose (`FastMCP`)

1. `ingest_website(url)` — Crawl and index a site, return `site_id`
2. `ask_website(site_id, question)` — Grounded answer with source citations
3. `get_company_profile(site_id)` — Structured JSON company profile
4. `compare_websites(site_ids, aspects)` — Side-by-side comparison
5. `get_knowledge_graph(site_id)` — Nodes and edges for visualization

---

## 4. Folder Structure

```text
web-instal/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app + FastMCP mount
│   │   ├── config.py            # Environment & model settings
│   │   ├── schemas.py           # Pydantic request/response models
│   │   ├── api/                 # Routes: ingest, chat, compare, graph
│   │   ├── services/
│   │   │   ├── crawler.py       # Crawl4AI
│   │   │   ├── chunker.py       # Heading-based markdown chunker
│   │   │   ├── embeddings.py    # Gemini embeddings
│   │   │   ├── vector_store.py  # Qdrant
│   │   │   ├── graph_store.py   # Neo4j
│   │   │   ├── extractor.py     # Gemini structured JSON extraction
│   │   │   ├── retriever.py     # Hybrid retrieval + reranker
│   │   │   └── comparer.py      # Multi-site profile comparison
│   │   └── mcp_server.py        # FastMCP tool definitions
│   ├── tests/
│   ├── eval/
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                    # Next.js (App Router + Tailwind)
│   └── src/
│       ├── app/                 # /, /chat, /compare, /graph
│       └── components/
├── docker-compose.yml           # qdrant + neo4j + backend
├── .env.example
├── PROJECT_BRIEF.md
└── README.md
```

---

## 5. Engineering & Code Style Rules

- Use Python 3.11+ type hints, `async`/`await` for I/O, Pydantic v2 models, and concise docstrings.
- Never commit real API keys; load secrets from `.env`.
- Enforce strict `site_id` filtering in Qdrant so websites never mix.
- Always include `source_url` citations; if context is insufficient, respond with `"I could not find this on the site"`.
- Respect `robots.txt`, limit max pages per crawl (e.g., 15 pages, same domain only), and never crawl login-protected content.
