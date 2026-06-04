# 🤖 John's AI — Customer Support Multi-Agent System

A Generative AI–powered multi-agent system that enables customer support executives to interact with both **structured customer data** (SQL) and **unstructured policy documents** (RAG) through a unified natural language interface.

---

## Architecture

```
User (Gradio UI)
        │
        ▼ HTTP requests
MCP Server (FastAPI — port 8000)
        │
   ┌────┴────┐
   │         │
SQL Agent   RAG Agent
   │         │
SQLite DB  FAISS + PDF chunks
```

### Components

| Component | Technology | Role |
|-----------|-----------|------|
| **Orchestrator** | LangGraph `StateGraph` | Classifies intent → routes to correct agent |
| **SQL Agent** | LangChain + GPT-4o-mini | NL → SQL → formatted answer |
| **RAG Agent** | FAISS + HuggingFace `all-MiniLM-L6-v2` + GPT-4o-mini | PDF chunking, embedding, semantic retrieval |
| **MCP Server** | FastAPI | Exposes agent tools as HTTP endpoints |
| **UI** | Gradio | Chat interface + PDF uploader |
| **Database** | SQLite | Customers, tickets, orders, products |
| **Vector Store** | FAISS | Policy document embeddings |

---

## Tech Stack

- **Core**: LangChain, LangGraph
- **LLM**: OpenAI GPT-4o-mini
- **Embeddings**: HuggingFace `all-MiniLM-L6-v2`
- **Vector DB**: FAISS
- **SQL DB**: SQLite
- **Server**: FastAPI (MCP Server)
- **UI**: Gradio

---

## Database Overview

The SQLite database contains 4 tables with synthetic customer data:

### `customers`
| Field | Type | Description |
|-------|------|-------------|
| id | INTEGER | Primary key |
| name | TEXT | Customer name |
| email | TEXT | Unique email |
| phone | TEXT | Phone number |
| tier | TEXT | `standard` / `premium` / `enterprise` |
| country | TEXT | Country |
| created_at | TEXT | Account creation date |

**Sample data:**
| Name | Tier | Country |
|------|------|---------|
| Ema Kowalski | premium | Canada |
| Aisha Ndiaye | enterprise | Canada |
| Marc Dubois | standard | Canada |
| Laura Martinez | enterprise | Canada |
| Sophie Tremblay | premium | Canada |
| Liam Chen | standard | Canada |
| Raj Patel | standard | Canada |
| Kevin O'Brien | standard | Canada |

### `products`
| Name | Category | Price |
|------|----------|-------|
| CloudSync Pro | Software | $49.99 |
| DataVault Enterprise | Software | $199.99 |
| SmartRouter X1 | Hardware | $89.99 |
| SecurePass Manager | Software | $29.99 |
| DevOps Toolkit | Software | $79.99 |

### `support_tickets`
| Field | Type | Description |
|-------|------|-------------|
| id | INTEGER | Primary key |
| customer_id | INTEGER | FK → customers |
| product_id | INTEGER | FK → products |
| title | TEXT | Ticket title |
| description | TEXT | Issue description |
| status | TEXT | `open` / `in_progress` / `resolved` / `closed` |
| priority | TEXT | `low` / `medium` / `high` / `critical` |
| created_at | TEXT | Creation date |
| resolved_at | TEXT | Resolution date |
| agent_notes | TEXT | Internal notes |

### `orders`
| Field | Type | Description |
|-------|------|-------------|
| id | INTEGER | Primary key |
| customer_id | INTEGER | FK → customers |
| product_id | INTEGER | FK → products |
| quantity | INTEGER | Number of items |
| total | REAL | Total amount ($) |
| status | TEXT | `pending` / `shipped` / `delivered` / `returned` |
| order_date | TEXT | Order date |

---

## Setup

### 1. Clone & install

```bash
git clone https://github.com/aminaibam/customer-support-agent.git
cd customer-support-agent
python -m venv venv
source venv/bin/activate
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

### 4. Start the MCP Server

```bash
python -m uvicorn app.mcp_server.server:app --host 0.0.0.0 --port 8000
```

Interactive API docs available at: `http://localhost:8000/docs`

### 5. Launch the Gradio UI

```bash
python app/ui/gradio_app.py
```

---

## MCP Server Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/tools` | List available tools |
| POST | `/tools/query_customers` | Query customer data via SQL Agent |
| POST | `/tools/query_policies` | Query policy documents via RAG Agent |
| POST | `/tools/ingest_pdf` | Upload and index a PDF document |

Example:
```bash
curl -X POST http://localhost:8000/tools/query_customers \
     -H "Content-Type: application/json" \
     -d '{"question": "Give me Ema profile and past tickets"}'
```

---

## Usage Examples

### Customer data (SQL Agent)
- *"Give me a quick overview of customer Ema's profile and past support tickets"*
- *"Show me all critical open tickets"*
- *"Which customers have enterprise tier accounts?"*
- *"How many tickets were resolved last month?"*

### Policy documents (RAG Agent)
- *"What is the refund policy?"*
- *"What are the warranty terms for hardware products?"*
- *"What SLA do enterprise customers get?"*

### Both agents
- *"Can Ema get a refund on her returned order based on the refund policy?"*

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
│   │   └── server.py            # FastAPI MCP Server
│   └── ui/
│       └── gradio_app.py        # Gradio chat interface
├── TCS_assignement.ipynb        # Google Colab notebook
├── requirements.txt
├── .env.example
└── README.md
```

---

## Demo Video

[Link to be added]

---

## Author

Built as part of the TCS Canada technical assessment.
