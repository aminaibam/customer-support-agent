# 🎯 John's AI — Customer Support Multi-Agent System

A Generative AI–powered multi-agent system that lets customer support executives interact with both **structured customer data** (SQL) and **unstructured policy documents** (RAG) through a unified natural language interface.

---

## Architecture

```
User (Streamlit UI)
        │
        ▼
 LangGraph Orchestrator
  (Intent classification)
        │
   ┌────┴────┐
   │         │
SQL Agent   RAG Agent
   │         │
SQLite DB  FAISS + PDF chunks
   │         │
   └────┬────┘
        │
   MCP Server (FastAPI)
   /tools/query_customers
   /tools/query_policies
   /tools/ingest_pdf
```

### Components

| Component | Technology | Role |
|-----------|-----------|------|
| **Orchestrator** | LangGraph `StateGraph` | Classifies intent → routes to correct agent |
| **SQL Agent** | LangChain + GPT-4o-mini | NL → SQL → formatted answer |
| **RAG Agent** | FAISS + text-embedding-3-small + GPT-4o-mini | PDF chunking, embedding, semantic retrieval |
| **MCP Server** | FastAPI | Exposes agent tools as HTTP endpoints |
| **UI** | Streamlit | Chat interface + PDF uploader |
| **Database** | SQLite | Customers, tickets, orders, products |
| **Vector Store** | FAISS (persisted) | Policy document embeddings |

---

## Setup

### 1. Clone & install

```bash
git clone https://github.com/YOUR_USERNAME/customer-support-agent.git
cd customer-support-agent
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env and add your OpenAI API key:
# OPENAI_API_KEY=sk-...
```

### 3. Initialize the database

```bash
python -m app.database.seed_data
```

This creates `data/customer_support.db` with:
- **8 customers** (standard / premium / enterprise tiers)
- **5 products** (software + hardware)
- **10 support tickets** (various statuses and priorities)
- **10 orders** (including one return)

### 4. (Optional) Add policy PDFs

Drop any company policy PDFs into `data/policies/`, or upload them directly via the Streamlit sidebar. Suggested public sources:
- [Shopify Refund Policy](https://www.shopify.com/legal/privacy)
- Any publicly available SLA / Terms of Service PDF

---

## Running the Application

### Option A: Streamlit UI only (recommended for demo)

```bash
streamlit run app/ui/streamlit_app.py
```

Open `http://localhost:8501`

### Option B: MCP Server only

```bash
python -m app.mcp_server.server
# API docs: http://localhost:8000/docs
```

### Option C: Both (production setup)

Terminal 1:
```bash
python -m app.mcp_server.server
```

Terminal 2:
```bash
streamlit run app/ui/streamlit_app.py
```

---

## Usage

### SQL queries (customer data)

| Example query | What happens |
|---|---|
| "Give me a quick overview of Ema's profile and past tickets" | JOINs customers + tickets, formats profile |
| "Show all critical open tickets" | Filters by priority + status |
| "Which customers have enterprise accounts?" | Filters by tier |
| "How much has Aisha spent in total?" | SUM on orders |

### RAG queries (policy documents)

| Example query | What happens |
|---|---|
| "What is the refund policy?" | Retrieves top-k chunks, generates summary |
| "What are the warranty terms?" | Semantic search over ingested PDFs |
| "What SLA do enterprise customers get?" | Context-aware policy answer |

### Mixed queries (both agents)

| Example query | What happens |
|---|---|
| "Can Liam get a refund on his returned order?" | SQL → Liam's order + RAG → refund policy |

---

## MCP Server API

```
GET  /health                   → {"status": "ok"}
GET  /tools                    → list of available tools
POST /tools/query_customers    → {"question": "..."} → SQL answer
POST /tools/query_policies     → {"question": "..."} → RAG answer
POST /tools/ingest_pdf         → multipart/form-data (file) → ingest status
```

Interactive docs: `http://localhost:8000/docs`

---

## Project Structure

```
customer-support-agent/
├── app/
│   ├── agents/
│   │   ├── orchestrator.py      # LangGraph StateGraph (intent → route)
│   │   ├── sql_agent.py         # NL-to-SQL + answer generation
│   │   └── rag_agent.py         # PDF ingest + semantic retrieval
│   ├── database/
│   │   └── seed_data.py         # SQLite schema + synthetic data
│   ├── mcp_server/
│   │   └── server.py            # FastAPI MCP server
│   └── ui/
│       └── streamlit_app.py     # Chat interface + PDF uploader
├── data/
│   ├── customer_support.db      # SQLite DB (auto-created)
│   ├── faiss_index/             # FAISS vector store (auto-created)
│   ├── policies/                # Drop PDFs here
│   └── uploads/                 # PDFs uploaded via UI
├── requirements.txt
├── .env.example
└── README.md
```

---

## Design Decisions

**Why LangGraph?** The orchestrator needs to maintain state across multiple agent calls and support conditional routing. LangGraph's `StateGraph` makes this explicit and debuggable.

**Why FAISS over a managed vector DB?** Zero infrastructure for an assessment demo. FAISS persists to disk and loads instantly. Easily swapped for Pinecone/Weaviate in production.

**Why SQLite?** Portable, zero-config, and sufficient for the demo dataset. The SQL Agent generates standard SQL that works with any database.

**Why GPT-4o-mini?** Cost-efficient for classification and summarization. The model used can be overridden via the `OPENAI_MODEL` environment variable.

---

## Demo Video

[Link to be added]

---

## Author

Built as part of the TCS Canada technical assessment.
