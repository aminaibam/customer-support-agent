"""
Gradio UI — John's AI Customer Support Assistant
Run: python app/ui/gradio_app.py
"""
import sys, os

# Add project root to path works on Colab and locally
if '/content' in os.getcwd():
    sys.path.insert(0, os.getcwd())
else:
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.agents.sql_agent import SQLAgent
from app.agents.rag_agent import RAGAgent
from app.agents.orchestrator import Orchestrator
from app.database.seed_data import init_db
import gradio as gr

init_db()
sql_agent = SQLAgent()
rag_agent = RAGAgent()
orchestrator = Orchestrator(sql_agent=sql_agent, rag_agent=rag_agent)


def chat(message, history):
    result = orchestrator.invoke(message)
    answer = result.get("final_answer", "No answer returned.")
    return answer


def ingest(file):
    if file is None:
        return "⚠️ No file selected. Please select a PDF file first."
    file_path = file if isinstance(file, str) else file.name
    try:
        result = rag_agent.ingest_pdf(file_path)
        if result["status"] == "ingested":
            return f"✅ Successfully ingested: {result['filename']}\n   Pages: {result['pages']} — Chunks: {result['chunks']}"
        return f"ℹ️ {result['filename']} already in knowledge base."
    except Exception as e:
        return f"❌ Error: {e}"


def get_kb_status():
    files = rag_agent.ingested_files
    if not files:
        return "No documents indexed yet."
    return "\n".join([f"• {f}" for f in files])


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
                    "Show me all critical open tickets",
                ],
                type="messages"
            )
        with gr.Column(scale=1, min_width=280):
            gr.Markdown("### 📄 Upload Policy Document")
            pdf_input = gr.File(label="Select or drop a PDF file here", file_types=[".pdf"])
            ingest_btn = gr.Button("Ingest Document", variant="primary", size="lg")
            ingest_output = gr.Textbox(label="Ingestion Result", lines=3, interactive=False)
            gr.Markdown("---")
            gr.Markdown("### 📚 Knowledge Base")
            kb_status = gr.Textbox(label="Indexed Documents", value=get_kb_status(), lines=4, interactive=False)
            refresh_btn = gr.Button("🔄 Refresh Status", size="sm")
            ingest_btn.click(fn=ingest, inputs=pdf_input, outputs=ingest_output)
            refresh_btn.click(fn=get_kb_status, inputs=None, outputs=kb_status)
            ingest_btn.click(fn=get_kb_status, inputs=None, outputs=kb_status)

if __name__ == "__main__":
    demo.launch(share=True)
