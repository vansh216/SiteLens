# SiteLens — Website Intelligence Agent (GraphRAG + MCP)

A GraphRAG + MCP chatbot that crawls any company website, answers questions with source-grounded citations, visualizes the company's knowledge graph, compares 2–5 companies side-by-side, and exposes its tools via an MCP server.

---

## Tech Stack

- **Frontend:** Next.js (App Router), Tailwind CSS, `react-force-graph`
- **Backend:** FastAPI (Python 3.11+, async), Pydantic
- **LLM & Embeddings:** Gemini API
- **Crawling:** Crawl4AI
- **Vector DB:** Qdrant
- **Graph DB:** Neo4j
- **MCP:** Official Python MCP SDK (`FastMCP`)

---

## Quick Start (Local Development)

### 1. Configure environment variables

Copy `.env.example` to `.env` and add your Gemini API key:

```bash
cp .env.example .env
```

Set `GEMINI_API_KEY` inside `.env`.

### 2. Start Qdrant, Neo4j, and Backend with Docker Compose

```bash
docker compose up -d qdrant neo4j
```

- **Qdrant Dashboard:** http://localhost:6333/dashboard
- **Neo4j Browser:** http://localhost:7474 (`neo4j` / `password123`)

To run the FastAPI backend via Docker as well:

```bash
docker compose up --build backend
```

Or run the FastAPI backend locally with Python 3.11+:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- **FastAPI Swagger Docs:** http://localhost:8000/docs

### 3. Start the Next.js Frontend

```bash
cd frontend
npm install
npm run dev
```

- **Frontend App:** http://localhost:3000

---

## Project Status

- [x] **Step 1:** Project setup (`PROJECT_BRIEF.md`, folder structure, `docker-compose.yml`, `.env.example`, `README.md`)
- [ ] **Step 2:** Ingestion (`crawler.py`, `chunker.py` + unit tests)
- [ ] **Step 3:** Vector store + RAG endpoint (`embeddings.py`, `vector_store.py`, `/api/ingest`, `/api/chat`)
- [ ] **Step 4:** Knowledge Graph extraction (`extractor.py`, `graph_store.py`, `/api/graph`)
- [ ] **Step 5:** Multi-site comparison + FastMCP server (`comparer.py`, `mcp_server.py`)
- [ ] **Step 6:** Next.js UI (`/chat`, `/compare`, `/graph`)
