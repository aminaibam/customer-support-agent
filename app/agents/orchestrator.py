"""
Orchestrator: a LangGraph StateGraph that classifies the user's intent
and routes the query to the SQL Agent or RAG Agent accordingly.
"""
from __future__ import annotations

from typing import TypedDict, Literal

from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langgraph.graph import StateGraph, END

from app.agents.sql_agent import SQLAgent
from app.agents.rag_agent import RAGAgent

# ── State definition ───────────────────────────────────────────────────────────

class AgentState(TypedDict):
    question:    str
    intent:      str          # "sql" | "rag" | "both" | "unknown"
    sql_result:  dict | None
    rag_result:  dict | None
    final_answer: str


# ── Intent classification ──────────────────────────────────────────────────────

CLASSIFIER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You classify customer support queries. Respond with EXACTLY ONE word.

- "sql"  → query about customer profiles, orders, support tickets, purchase history, account data
- "rag"  → query about company policies, refund rules, warranty terms, SLAs, product documentation
- "both" → ONLY when the question EXPLICITLY asks for BOTH customer data AND a policy AT THE SAME TIME
- "unknown" → greetings, small talk

IMPORTANT: Default to "sql" or "rag" alone. Only use "both" if the user clearly asks 
for a customer's data AND a policy in the same sentence.

Examples:
"Tell me about Ema's open tickets" → sql
"What is the refund policy?" → rag
"Give me Ema's profile and past support tickets" → sql
"What is Atlassian's SLA?" → rag
"Can Ema get a refund based on the refund policy?" → both
"Show me Ema's profile AND the refund policy" → both
"""),
    ("human", "{question}"),
])


class Orchestrator:
    def __init__(self, sql_agent: SQLAgent, rag_agent: RAGAgent):
        self.sql_agent = sql_agent
        self.rag_agent = rag_agent
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
        self.classifier = CLASSIFIER_PROMPT | self.llm | StrOutputParser()
        self.graph = self._build_graph()

    # ── Graph nodes ────────────────────────────────────────────────────────────

    def _classify(self, state: AgentState) -> AgentState:
        intent = self.classifier.invoke({"question": state["question"]}).strip().lower()
        if intent not in ("sql", "rag", "both", "unknown"):
            intent = "unknown"
        return {**state, "intent": intent}

    def _run_sql(self, state: AgentState) -> AgentState:
        result = self.sql_agent.run(state["question"])
        return {**state, "sql_result": result}

    def _run_rag(self, state: AgentState) -> AgentState:
        result = self.rag_agent.run(state["question"])
        return {**state, "rag_result": result}

    def _run_both(self, state: AgentState) -> AgentState:
        state = self._run_sql(state)
        state = self._run_rag(state)
        return state

    def _handle_unknown(self, state: AgentState) -> AgentState:
        return {
            **state,
            "final_answer": (
                "Hello! I'm John's AI assistant. I can help you with:\n"
                "• **Customer data** – profiles, tickets, orders (e.g. 'Show me Ema's open tickets')\n"
                "• **Company policies** – refunds, warranties, SLAs (e.g. 'What is the refund policy?')\n"
                "\nHow can I help you today?"
            ),
        }

    def _merge_results(self, state: AgentState) -> AgentState:
        sql = state.get("sql_result")
        rag = state.get("rag_result")
        parts = []

        if sql:
            parts.append(sql['answer'])
        if rag:
            parts.append(rag['answer'])

        return {**state, "final_answer": "\n\n---\n\n".join(parts) if parts else "No results found."}

    # ── Routing ────────────────────────────────────────────────────────────────

    def _route(self, state: AgentState) -> Literal["sql", "rag", "both", "unknown"]:
        return state["intent"]

    # ── Graph construction ─────────────────────────────────────────────────────

    def _build_graph(self) -> StateGraph:
        g = StateGraph(AgentState)

        g.add_node("classify",      self._classify)
        g.add_node("sql",           self._run_sql)
        g.add_node("rag",           self._run_rag)
        g.add_node("both",          self._run_both)
        g.add_node("unknown",       self._handle_unknown)
        g.add_node("merge",         self._merge_results)

        g.set_entry_point("classify")

        g.add_conditional_edges(
            "classify",
            self._route,
            {
                "sql":     "sql",
                "rag":     "rag",
                "both":    "both",
                "unknown": "unknown",
            },
        )

        g.add_edge("sql",     "merge")
        g.add_edge("rag",     "merge")
        g.add_edge("both",    "merge")
        g.add_edge("merge",   END)
        g.add_edge("unknown", END)

        return g.compile()

    # ── Public interface ───────────────────────────────────────────────────────

    def invoke(self, question: str) -> dict:
        """
        Run the full graph and return the final state.
        Keys: question, intent, sql_result, rag_result, final_answer
        """
        initial: AgentState = {
            "question":    question,
            "intent":      "",
            "sql_result":  None,
            "rag_result":  None,
            "final_answer": "",
        }
        return self.graph.invoke(initial)
