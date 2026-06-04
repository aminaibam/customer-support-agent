# Support Copilot — Customer Support Multi-Agent System

A Generative-AI multi-agent system that lets a customer-support executive query, in
natural language, both **structured customer data** (SQL) and **unstructured policy
documents** (RAG) from one chat interface.

**🌐 Languages:** [English](#english) · [Français](#français)

---

## English

### Overview

A **LangGraph** orchestrator classifies each question and routes it to the right
capability. Every capability is exposed as a tool on a **real Model Context Protocol
(MCP) server** (FastMCP, JSON-RPC) and called by the orchestrator over MCP. For
questions that need both customer data *and* a policy, the orchestrator runs both and
**synthesises** a single grounded answer.

The default LLM is **Ollama** (fully local, **no API key**); Gemini, OpenAI and Groq
are one env var away. Embeddings are always local & free.

### Architecture

```
            Gradio UI
                │  (in-process)
                ▼
     LangGraph Orchestrator ───────────►  classify → route → synthesise
     (also an MCP client)                 condense follow-ups (chat memory)
                │  MCP (JSON-RPC)
                ▼
        MCP Server (FastMCP)
        ├── query_customers ──►  SQL Agent  ──►  SQLite (read-only)
        ├── query_policies  ──►  RAG Agent  ──►  FAISS + HuggingFace `all-MiniLM-L6-v2` + GPT-4o-mini
        ├── ingest_pdf      ──►  RAG Agent  ──►  PDF → chunks → vectors
        └── list_policies   ──►  RAG Agent  ──►  documents in the knowledge base
```

| Component | Technology | Role |
|-----------|-----------|------|
| **Orchestrator** | LangGraph `StateGraph` (+ MCP client) | Intent classification, follow-up condensing, cross-agent synthesis |
| **MCP Server** | FastMCP (`mcp`) | Real MCP server exposing the agent tools over JSON-RPC |
| **SQL Agent** | LangChain + configurable LLM | NL → validated read-only SQL → answer |
| **RAG Agent** | LangChain + Chroma + HF embeddings | PDF ingest, semantic retrieval, cited answers |
| **UI** | Gradio | Chat + PDF upload; surfaces sources & generated SQL |
| **SQL DB** | SQLite | Customers, tickets, orders, products |
| **Vector DB** | Chroma (cosine) | Policy-document embeddings |

### How it works (request lifecycle)

1. You type a question in the Gradio chat. The UI calls `orchestrator.invoke(question, history)` in-process.
2. **Condense** — the orchestrator rewrites follow-ups into a standalone question using chat history (so "and her orders?" resolves).
3. **Classify** — an LLM labels the intent: `sql` · `rag` · `both` · `unknown`.
4. **Route** — the LangGraph graph calls the matching MCP tool(s) on the MCP server:
   - `sql` → `query_customers` → SQL Agent writes a validated, read-only `SELECT`, runs it on SQLite, and phrases the answer.
   - `rag` → `query_policies` → RAG Agent embeds the question, retrieves the top policy chunks from Chroma, and answers **with cited sources**.
   - `both` → runs both, then an LLM **synthesises** one answer that reasons across the data and the policy.
5. The UI renders the answer, plus collapsible **Sources** and **generated SQL & data** panels.

### Quick start

Requires **Python ≥ 3.10**.

```bash
git clone https://github.com/BoubacarHamaBague/customer-support-agent.git
cd customer-support-agent

python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # or: pip install -r requirements.txt

# Default provider is Ollama — NO API KEY needed. Install Ollama
# (https://ollama.com/download), then pull the small default model:
ollama pull qwen2.5:3b

python -m scripts.bootstrap      # seed the DB + generate & ingest sample policy PDFs
./run.sh                         # starts the MCP server AND the UI (Ctrl-C stops both)
```

Open the printed local URL (default http://127.0.0.1:7860). No `.env` is required for
the default (Ollama) setup.

> **Knowledge base contents:** the bundled documents are faithful excerpts of three
> **real, publicly available agreements** — the **Atlassian Customer Agreement**, the
> **Check Point Direct Support Program SLA**, and the **HubSpot Customer Terms of
> Service** — which the example questions below assume. To use the full original PDFs
> (or your own), drop them into `data/policies/` and re-run `python -m scripts.bootstrap`,
> or upload them from the UI's "Knowledge base" tab. The RAG pipeline ingests any PDF.

#### Using a cloud provider instead (optional)

Copy `cp .env.example .env` and set `LLM_PROVIDER` + the matching key:

- **Gemini** (free, no credit card — <https://aistudio.google.com/apikey>): `LLM_PROVIDER=gemini` + `GOOGLE_API_KEY=...`
- **OpenAI**: `LLM_PROVIDER=openai` + `OPENAI_API_KEY=sk-...`
- **Groq** (free tier): `LLM_PROVIDER=groq` + `GROQ_API_KEY=...`

Embeddings stay local & free (`BAAI/bge-small-en-v1.5`) regardless of provider.

### Running the pieces individually

```bash
python -m scripts.bootstrap          # one-time: DB + sample policies
python -m app.mcp_server.server      # MCP server (streamable-http on :8000/mcp)
python -m app.ui.gradio_app          # UI (connects to the orchestrator → MCP)
```

**Connect another MCP client** (it's a real MCP server) over stdio:

```bash
MCP_TRANSPORT=stdio python -m app.mcp_server.server
```

Tools: `query_customers`, `query_policies`, `ingest_pdf`, `list_policies`.

### Premium web UI (React)

A polished **React + Vite + Tailwind** frontend ships alongside the Gradio UI. It talks
to a thin **FastAPI gateway** that calls the same orchestrator:

`React → FastAPI gateway → LangGraph orchestrator → MCP server → agents`

**Production** (the gateway serves the built app):

```bash
cd frontend && npm install && npm run build && cd ..
python -m app.mcp_server.server      # terminal 1 — MCP server
python -m app.web.api                # terminal 2 — serves the UI at http://localhost:8500
```

**Dev** (hot reload): run the MCP server and `python -m app.web.api`, then
`cd frontend && npm run dev` and open http://localhost:5173 (Vite proxies `/api`).

### Example questions

- "Give me an overview of Ema's profile and recent support tickets" → **SQL**
- "What are Check Point's SLA response times for a Severity 1 issue?" → **RAG** (with cited sources)
- "What is Atlassian's return and refund policy?" → **RAG**
- "Based on the return policy, is Ema eligible to return her recent order?" → **both** (synthesis)

### Project structure

```
app/
├── config.py            # env-driven settings (loads .env once)
├── llm.py               # LLM provider factory (ollama/gemini/openai/groq)
├── agents/
│   ├── orchestrator.py  # LangGraph StateGraph + MCP client + synthesis
│   ├── sql_agent.py     # NL→SQL with read-only + SELECT-only guard
│   └── rag_agent.py     # Chroma RAG with cited sources
├── database/seed_data.py
├── mcp_server/server.py # real FastMCP server
├── ui/gradio_app.py     # alternative Gradio UI
└── web/api.py           # FastAPI gateway for the React frontend
frontend/                # React + Vite + Tailwind premium UI
scripts/                 # bootstrap + sample policy generator
tests/                   # pytest suite
```

### Testing

```bash
pytest        # 38 tests
ruff check .  # lint
```

### Security notes

- The SQL Agent runs only **single, validated, read-only `SELECT`** queries on a `mode=ro` connection — LLM-generated SQL cannot mutate the database.
- The vector store is **Chroma** (no `pickle` / no `allow_dangerous_deserialization`).
- The Gradio public tunnel is **off by default** (`GRADIO_SHARE=false`); the MCP server binds to localhost.
- PDF ingestion is confined to the project's `data/` document directories.

### Demo video

_Add your demo URL here:_ **[paste demo video link]**

Suggested 2–3 min script: run `scripts.bootstrap`, ask the Ema profile question, open
"View generated SQL & data", ask the Atlassian return-policy question and show the cited
source, then ask the combined return-eligibility question.

---

## Français

### Présentation

Un système multi-agents d'IA générative qui permet à un agent du support client
d'interroger, en langage naturel, à la fois ses **données clients structurées** (SQL)
et ses **documents de politique non structurés** (RAG), depuis une seule interface de
chat.

Un orchestrateur **LangGraph** classe chaque question et la route vers la bonne
capacité. Chaque capacité est exposée comme un outil sur un **vrai serveur Model
Context Protocol (MCP)** (FastMCP, JSON-RPC) et appelée par l'orchestrateur via MCP.
Pour les questions qui nécessitent **à la fois** des données client *et* une politique,
l'orchestrateur exécute les deux puis **synthétise** une réponse unique et sourcée.

Le LLM par défaut est **Ollama** (100 % local, **sans clé API**) ; Gemini, OpenAI et
Groq sont à une variable d'environnement près. Les embeddings sont toujours locaux et
gratuits.

### Architecture

```
            UI Gradio
                │  (en process)
                ▼
   Orchestrateur LangGraph ───────────►  classer → router → synthétiser
   (aussi client MCP)                    condenser les questions de suivi (mémoire)
                │  MCP (JSON-RPC)
                ▼
        Serveur MCP (FastMCP)
        ├── query_customers ──►  Agent SQL  ──►  SQLite (lecture seule)
        ├── query_policies  ──►  Agent RAG  ──►  Chroma + embeddings bge-small
        ├── ingest_pdf      ──►  Agent RAG  ──►  PDF → fragments → vecteurs
        └── list_policies   ──►  Agent RAG  ──►  documents de la base de connaissances
```

| Composant | Technologie | Rôle |
|-----------|-------------|------|
| **Orchestrateur** | LangGraph `StateGraph` (+ client MCP) | Classification d'intention, condensation des suivis, synthèse inter-agents |
| **Serveur MCP** | FastMCP (`mcp`) | Vrai serveur MCP exposant les outils via JSON-RPC |
| **Agent SQL** | LangChain + LLM configurable | NL → SQL lecture seule validé → réponse |
| **Agent RAG** | LangChain + Chroma + embeddings HF | Ingestion PDF, recherche sémantique, réponses sourcées |
| **UI** | Gradio | Chat + upload PDF ; affiche les sources et le SQL généré |
| **Base SQL** | SQLite | Clients, tickets, commandes, produits |
| **Base vectorielle** | Chroma (cosinus) | Embeddings des documents de politique |

### Comment ça marche (cycle d'une requête)

1. Tu tapes une question dans le chat Gradio. L'UI appelle `orchestrator.invoke(question, history)` en process.
2. **Condensation** — l'orchestrateur réécrit les suivis en question autonome à partir de l'historique (« et ses commandes ? » est résolu).
3. **Classification** — un LLM étiquette l'intention : `sql` · `rag` · `both` · `unknown`.
4. **Routage** — le graphe LangGraph appelle le(s) outil(s) MCP correspondant(s) sur le serveur MCP :
   - `sql` → `query_customers` → l'agent SQL écrit un `SELECT` validé en lecture seule, l'exécute sur SQLite et formule la réponse.
   - `rag` → `query_policies` → l'agent RAG vectorise la question, récupère les meilleurs fragments dans Chroma, et répond **avec sources citées**.
   - `both` → exécute les deux, puis un LLM **synthétise** une réponse qui raisonne sur les données et la politique.
5. L'UI affiche la réponse, plus des panneaux repliables **Sources** et **SQL & données générés**.

### Démarrage rapide

Nécessite **Python ≥ 3.10**.

```bash
git clone https://github.com/BoubacarHamaBague/customer-support-agent.git
cd customer-support-agent

python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # ou : pip install -r requirements.txt

# Fournisseur par défaut = Ollama — AUCUNE CLÉ requise. Installe Ollama
# (https://ollama.com/download), puis télécharge le petit modèle par défaut :
ollama pull qwen2.5:3b

python -m scripts.bootstrap      # initialise la DB + génère & ingère les PDF d'exemple
./run.sh                         # démarre le serveur MCP ET l'UI (Ctrl-C arrête les deux)
```

Ouvre l'URL locale affichée (défaut http://127.0.0.1:7860). Aucun `.env` n'est requis
pour le setup par défaut (Ollama).

> **Contenu de la base de connaissances :** les documents fournis sont des extraits
> fidèles de trois **accords réels et publics** — l'**Atlassian Customer Agreement**, le
> **Check Point Direct Support Program SLA** et les **HubSpot Customer Terms of Service**
> — que supposent les exemples ci-dessous. Pour utiliser les PDF originaux complets (ou
> les tiens), dépose-les dans `data/policies/` et relance `python -m scripts.bootstrap`,
> ou charge-les depuis l'onglet « Knowledge base » de l'UI. Le pipeline RAG ingère
> n'importe quel PDF.

#### Utiliser un fournisseur cloud (optionnel)

Copie `cp .env.example .env` et règle `LLM_PROVIDER` + la clé correspondante :

- **Gemini** (gratuit, sans carte — <https://aistudio.google.com/apikey>) : `LLM_PROVIDER=gemini` + `GOOGLE_API_KEY=...`
- **OpenAI** : `LLM_PROVIDER=openai` + `OPENAI_API_KEY=sk-...`
- **Groq** (free tier) : `LLM_PROVIDER=groq` + `GROQ_API_KEY=...`

Les embeddings restent locaux et gratuits (`BAAI/bge-small-en-v1.5`) quel que soit le fournisseur.

### Lancer les composants séparément

```bash
python -m scripts.bootstrap          # une fois : DB + politiques d'exemple
python -m app.mcp_server.server      # serveur MCP (streamable-http sur :8000/mcp)
python -m app.ui.gradio_app          # UI (se connecte à l'orchestrateur → MCP)
```

**Connecter un autre client MCP** (c'est un vrai serveur MCP) via stdio :

```bash
MCP_TRANSPORT=stdio python -m app.mcp_server.server
```

Outils : `query_customers`, `query_policies`, `ingest_pdf`, `list_policies`.

### UI web premium (React)

Un frontend **React + Vite + Tailwind** soigné est livré en plus de l'UI Gradio. Il
parle à une fine **passerelle FastAPI** qui appelle le même orchestrateur :

`React → passerelle FastAPI → orchestrateur LangGraph → serveur MCP → agents`

**Production** (la passerelle sert l'app buildée) :

```bash
cd frontend && npm install && npm run build && cd ..
python -m app.mcp_server.server      # terminal 1 — serveur MCP
python -m app.web.api                # terminal 2 — sert l'UI sur http://localhost:8500
```

**Dev** (rechargement à chaud) : lance le serveur MCP et `python -m app.web.api`, puis
`cd frontend && npm run dev` et ouvre http://localhost:5173 (Vite proxie `/api`).

### Exemples de questions

- « Donne-moi un aperçu du profil d'Ema et de ses tickets récents » → **SQL**
- « Quels sont les délais de réponse SLA de Check Point pour une Sévérité 1 ? » → **RAG** (avec sources citées)
- « Quelle est la politique de retour et de remboursement d'Atlassian ? » → **RAG**
- « Selon la politique de retour, Ema peut-elle retourner sa commande récente ? » → **both** (synthèse)

### Structure du projet

```
app/
├── config.py            # réglages via env (charge .env une fois)
├── llm.py               # factory de fournisseur LLM (ollama/gemini/openai/groq)
├── agents/
│   ├── orchestrator.py  # StateGraph LangGraph + client MCP + synthèse
│   ├── sql_agent.py     # NL→SQL avec garde-fou lecture seule + SELECT
│   └── rag_agent.py     # RAG Chroma avec sources citées
├── database/seed_data.py
├── mcp_server/server.py # vrai serveur FastMCP
├── ui/gradio_app.py     # UI Gradio alternative
└── web/api.py           # passerelle FastAPI pour le frontend React
frontend/                # UI premium React + Vite + Tailwind
scripts/                 # bootstrap + générateur de politiques d'exemple
tests/                   # suite pytest
```

### Tests

```bash
pytest        # 38 tests
ruff check .  # lint
```

### Notes de sécurité

- L'agent SQL n'exécute que des `SELECT` **uniques, validés et en lecture seule** sur une connexion `mode=ro` — le SQL généré par le LLM ne peut pas modifier la base.
- La base vectorielle est **Chroma** (aucun `pickle` / aucune désérialisation dangereuse).
- Le tunnel public Gradio est **désactivé par défaut** (`GRADIO_SHARE=false`) ; le serveur MCP écoute en local.
- L'ingestion PDF est confinée aux dossiers de documents du projet (`data/`).

### Vidéo démo

_Ajoute l'URL de ta démo ici :_ **[coller le lien de la vidéo]**

Script suggéré (2–3 min) : lancer `scripts.bootstrap`, poser la question sur le profil
d'Ema, ouvrir « View generated SQL & data », poser la question sur la politique de retour
Atlassian et montrer la source citée, puis poser la question combinée d'éligibilité au
retour.
