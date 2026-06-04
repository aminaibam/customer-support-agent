"""
RAG Agent: ingests PDF policy documents, stores chunks in a FAISS
vector store, and answers questions using GPT-4o with retrieved context.
"""
from __future__ import annotations

import pickle
from pathlib import Path
from typing import Optional

from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_openai import ChatOpenAI
from langchain_community.vectorstores import FAISS
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

VECTOR_STORE_PATH = Path(__file__).parent.parent.parent / "data" / "faiss_index"

RAG_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are a knowledgeable customer support assistant named John's AI.
Answer the question using ONLY the provided context from company policy documents.
If the answer isn't in the context, say so clearly — do not make up information.
Be concise, accurate, and friendly. Quote specific policy sections when relevant.

Context from policy documents:
{context}
"""),
    ("human", "{question}"),
])


class RAGAgent:
    def __init__(self, model: str = "gpt-4o-mini"):
        self.embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
        self.llm = ChatOpenAI(model=model, temperature=0)
        self.vector_store: Optional[FAISS] = None
        self.ingested_files: list[str] = []
        self._load_existing_index()

    # ── Index management ────────────────────────────────────────────────────

    def _load_existing_index(self):
        """Load a persisted FAISS index if available."""
        meta_path = VECTOR_STORE_PATH / "meta.pkl"
        if VECTOR_STORE_PATH.exists() and meta_path.exists():
            try:
                self.vector_store = FAISS.load_local(
                    str(VECTOR_STORE_PATH),
                    self.embeddings,
                    allow_dangerous_deserialization=True,
                )
                with open(meta_path, "rb") as f:
                    self.ingested_files = pickle.load(f)
                print(f"✅ FAISS index loaded ({len(self.ingested_files)} files)")
            except Exception as e:
                print(f"⚠️  Could not load FAISS index: {e}")

    def _save_index(self):
        VECTOR_STORE_PATH.mkdir(parents=True, exist_ok=True)
        self.vector_store.save_local(str(VECTOR_STORE_PATH))
        with open(VECTOR_STORE_PATH / "meta.pkl", "wb") as f:
            pickle.dump(self.ingested_files, f)

    def ingest_pdf(self, pdf_path: str | Path) -> dict:
        """
        Load a PDF, chunk it, embed it, and add it to the FAISS index.
        Returns a summary dict.
        """
        pdf_path = Path(pdf_path)
        filename = pdf_path.name

        if filename in self.ingested_files:
            return {"status": "already_ingested", "filename": filename, "chunks": 0}

        # Load PDF
        loader = PyPDFLoader(str(pdf_path))
        docs = loader.load()

        # Chunk
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=100,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        chunks = splitter.split_documents(docs)

        # Add source metadata
        for chunk in chunks:
            chunk.metadata["source_file"] = filename

        # Embed & store
        if self.vector_store is None:
            self.vector_store = FAISS.from_documents(chunks, self.embeddings)
        else:
            self.vector_store.add_documents(chunks)

        self.ingested_files.append(filename)
        self._save_index()

        return {
            "status": "ingested",
            "filename": filename,
            "pages": len(docs),
            "chunks": len(chunks),
        }

    # ── Retrieval & QA ──────────────────────────────────────────────────────

    def run(self, question: str, k: int = 5) -> dict[str, str]:
        """
        Retrieve relevant chunks and generate an answer.
        Returns {"answer": str, "sources": list[str]}
        """
        if self.vector_store is None:
            return {
                "answer": "No policy documents have been ingested yet. "
                          "Please upload a PDF using the sidebar.",
                "sources": [],
            }

        retriever = self.vector_store.as_retriever(
            search_type="similarity",
            search_kwargs={"k": k},
        )

        def format_docs(docs):
            parts = []
            for d in docs:
                src = d.metadata.get("source_file", "unknown")
                page = d.metadata.get("page", "?")
                parts.append(f"[{src}, p.{page}]\n{d.page_content}")
            return "\n\n---\n\n".join(parts)

        chain = (
            {"context": retriever | format_docs, "question": RunnablePassthrough()}
            | RAG_PROMPT
            | self.llm
            | StrOutputParser()
        )

        answer = chain.invoke(question)

        # Collect source files for display
        retrieved = retriever.invoke(question)
        sources = list({d.metadata.get("source_file", "unknown") for d in retrieved})

        return {"answer": answer, "sources": sources}

   
