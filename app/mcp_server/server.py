"""
MCP Server (FastAPI) — exposes the SQL and RAG agents as HTTP tools
that can be consumed by any MCP-compatible client or the Gradio UI.

Endpoints:
  POST /tools/query_customers   → SQL Agent
  POST /tools/query_policies    → RAG Agent
  POST /tools/ingest_pdf        → RAG Agent PDF ingest
  GET  /tools                   → list available tools
  GET  /health                  → health check
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.agents.sql_agent import SQLAgent
from app.agents.rag_agent import RAGAgent

app = FastAPI(
    title="Customer Support MCP Server",
    description="Multi-agent system exposing SQL and RAG tools",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Lazy-init agents (shared across requests) ──────────────────────────────────

_sql_agent: SQLAgent | None = None
_rag_agent: RAGAgent | None = None


def get_sql_agent() -> SQLAgent:
    global _sql_agent
    if _sql_agent is None:
        _sql_agent = SQLAgent()
    return _sql_agent


def get_rag_agent() -> RAGAgent:
    global _rag_agent
    if _rag_agent is None:
        _rag_agent = RAGAgent()
    return _rag_agent


# ── Request / Response models ──────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str

class SQLResponse(BaseModel):
    answer: str
    sql: str
    raw_results: str

class RAGResponse(BaseModel):
    answer: str
    sources: list[str]

class IngestResponse(BaseModel):
    status: str
    filename: str
    pages: int | None = None
    chunks: int | None = None

class ToolInfo(BaseModel):
    name: str
    description: str
    endpoint: str
    method: str


# ── Tool registry ──────────────────────────────────────────────────────────────

@app.get("/tools", response_model=list[ToolInfo])
def list_tools():
    return [
        ToolInfo(
            name="query_customers",
            description="Query customer profiles, support tickets, and orders using natural language.",
            endpoint="/tools/query_customers",
            method="POST",
        ),
        ToolInfo(
            name="query_policies",
            description="Search company policy documents (PDF) and retrieve relevant sections.",
            endpoint="/tools/query_policies",
            method="POST",
        ),
        ToolInfo(
            name="ingest_pdf",
            description="Upload a PDF policy document to the knowledge base.",
            endpoint="/tools/ingest_pdf",
            method="POST",
        ),
    ]


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "agents": ["sql", "rag"]}


@app.post("/tools/query_customers", response_model=SQLResponse)
def query_customers(req: QueryRequest):
    try:
        result = get_sql_agent().run(req.question)
        return SQLResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tools/query_policies", response_model=RAGResponse)
def query_policies(req: QueryRequest):
    try:
        result = get_rag_agent().run(req.question)
        return RAGResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tools/ingest_pdf", response_model=IngestResponse)
async def ingest_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    upload_dir = Path("data/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest = upload_dir / file.filename

    content = await file.read()
    dest.write_bytes(content)

    try:
        result = get_rag_agent().ingest_pdf(dest)
        return IngestResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.mcp_server.server:app", host="0.0.0.0", port=8000, reload=True)
