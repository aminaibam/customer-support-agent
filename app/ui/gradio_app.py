"""
Gradio UI — John's AI Customer Support Assistant
Communicates with agents via the MCP Server (FastAPI).
Run: python app/ui/gradio_app.py
"""
import sys, os
import httpx

# Add project root to path — works on Colab and locally
if '/content' in os.getcwd():
    sys.path.insert(0, os.getcwd())
else:
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import gradio as gr

MCP_URL = os.environ.get("MCP_SERVER_URL", "http://localhost:8000")


# ── Intent classification ──────────────────────────────────────────────────────

def classify_intent(message: str) -> str:
    """Simple keyword-based pre-classification before calling the right endpoint."""
    msg = message.lower()
    
    sql_keywords = ["customer", "ticket", "order", "profile", "account", 
                    "ema", "marc", "aisha", "liam", "sophie", "raj", "laura", "kevin"]
    rag_keywords = ["policy", "refund", "warranty", "sla", "terms", "return",
                    "guarantee", "coverage", "agreement"]
    
    has_sql = any(k in msg for k in sql_keywords)
    has_rag = any(k in msg for k in rag_keywords)
    
    if has_sql and has_rag:
        return "both"
    elif has_rag:
        return "rag"
    elif has_sql:
        return "sql"
    else:
        return "sql"  # default


# ── Chat function ──────────────────────────────────────────────────────────────

def chat(message: str, history: list) -> str:
    intent = classify_intent(message)
    parts = []

    try:
        if intent in ("sql", "both"):
            response = httpx.post(
                f"{MCP_URL}/tools/query_customers",
                json={"question": message},
                timeout=60,
            )
            response.raise_for_status()
            parts.append(response.json()["answer"])

        if intent in ("rag", "both"):
            response = httpx.post(
                f"{MCP_URL}/tools/query_policies",
                json={"question": message},
                timeout=60,
            )
            response.raise_for_status()
            parts.append(response.json()["answer"])

    except httpx.ConnectError:
        return "❌ Cannot connect to MCP Server. Make sure it is running on port 8000."
    except Exception as e:
        return f"❌ Error: {e}"

    return "\n\n---\n\n".join(parts) if parts else "No answer returned."


# ── Ingest function ────────────────────────────────────────────────────────────

def ingest(file) -> str:
    if file is None:
        return "⚠️ No file selected. Please select a PDF file first."
    
    file_path = file if isinstance(file, str) else file.name
    
    try:
        with open(file_path, "rb") as f:
            response = httpx.post(
                f"{MCP_URL}/tools/ingest_pdf",
                files={"file": (os.path.basename(file_path), f, "application/pdf")},
                timeout=120,
            )
            response.raise_for_status()
            result = response.json()
            if result["status"] == "ingested":
                return f"✅ Successfully ingested: {result['filename']}\n   Pages: {result.get('pages', '?')} — Chunks: {result.get('chunks', '?')}"
            return f"ℹ️ {result['filename']} already in knowledge base."
    except httpx.ConnectError:
        return "❌ Cannot connect to MCP Server. Make sure it is running on port 8000."
    except Exception as e:
        return f"❌ Error: {e}"


# ── Knowledge base status ──────────────────────────────────────────────────────

def get_kb_status() -> str:
    try:
        response = httpx.get(f"{MCP_URL}/health", timeout=5)
        if response.status_code == 200:
            return "🟢 MCP Server is running."
        return "🔴 MCP Server is not responding."
    except Exception:
        return "🔴 MCP Server is not reachable."


# ── Gradio UI ──────────────────────────────────────────────────────────────────

with gr.Blocks(title="John's AI — Customer Support", theme=gr.themes.Soft(primary_hue="violet")) as demo:
    gr.Markdown("# 🤖 John's AI — Customer Support Multi-Agent System")
    with gr.Row():
        with gr.Column(scale=3):
            gr.ChatInterface(
                fn=chat,
                chatbot=gr.Chatbot(height=480, placeholder="Ask me anything about customers or policies..."),
                textbox=gr.Textbox(
                    placeholder="e.g. Give me an overview of customer Ema's profile...",
                    label="Your question",
                    submit_btn=True,
                ),
                examples=[
                    "Give me a quick overview of customer Ema's profile and past support tickets",
                    "What is the refund policy?",
                    "Can Ema get a refund on her returned order based on the refund policy?",
                ],
                type="messages"
            )
        with gr.Column(scale=1, min_width=280):
            gr.Markdown("### 📄 Upload Policy Document")
            pdf_input = gr.File(label="Select or drop a PDF file here", file_types=[".pdf"])
            ingest_btn = gr.Button("Ingest Document", variant="primary", size="lg")
            ingest_output = gr.Textbox(label="Ingestion Result", lines=3, interactive=False)
            gr.Markdown("---")
            gr.Markdown("### 🖥️ MCP Server Status")
            kb_status = gr.Textbox(label="Status", value=get_kb_status(), lines=2, interactive=False)
            refresh_btn = gr.Button("🔄 Refresh Status", size="sm")
            ingest_btn.click(fn=ingest, inputs=pdf_input, outputs=ingest_output)
            refresh_btn.click(fn=get_kb_status, inputs=None, outputs=kb_status)

if __name__ == "__main__":
    demo.launch(share=True)
