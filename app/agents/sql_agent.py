"""
SQL Agent: translates natural language queries into SQL,
executes them against the SQLite database, and returns
a human-readable formatted response.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

DB_PATH = Path(__file__).parent.parent.parent / "data" / "customer_support.db"

# ── Schema snapshot sent to the LLM ───────────────────────────────────────────
DB_SCHEMA = """
Tables in the SQLite database:

customers(id, name, email, phone, tier, country, created_at)
  - tier: 'standard' | 'premium' | 'enterprise'

products(id, name, category, price)
  - category: 'Software' | 'Hardware'

support_tickets(id, customer_id, product_id, title, description,
                status, priority, created_at, resolved_at, agent_notes)
  - status:   'open' | 'in_progress' | 'resolved' | 'closed'
  - priority: 'low' | 'medium' | 'high' | 'critical'

orders(id, customer_id, product_id, quantity, total, status, order_date)
  - status: 'pending' | 'shipped' | 'delivered' | 'returned'
"""

NL_TO_SQL_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are an expert SQLite query writer for a customer support system.
Given the schema below and a natural language question, write ONE valid SQLite SELECT query.

Rules:
- Output ONLY the SQL query, no explanation, no markdown fences.
- Use JOINs when the question spans multiple tables.
- Use LIKE '%value%' for fuzzy name matching.
- Limit results to 50 rows max unless the user asks for more.
- Always alias columns clearly (e.g. c.name AS customer_name).

Schema:
{schema}
"""),
    ("human", "{question}"),
])

ANSWER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are a helpful customer support assistant named John's AI.
Given a user question and the raw SQL results, write a clear, concise, 
friendly response. Format tables nicely when there are multiple rows.
If results are empty, say so politely and suggest what the user might check.
"""),
    ("human", """Question: {question}

SQL Results:
{results}

Please provide a helpful response:"""),
])


class SQLAgent:
    def __init__(self, model: str = "gpt-4o-mini"):
        self.llm = ChatOpenAI(model=model, temperature=0)
        self.nl_to_sql = NL_TO_SQL_PROMPT | self.llm | StrOutputParser()
        self.answer_chain = ANSWER_PROMPT | self.llm | StrOutputParser()

    def _run_query(self, sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        """Execute SQL and return (columns, rows)."""
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.execute(sql)
            rows = cur.fetchall()
            if not rows:
                return [], []
            columns = list(rows[0].keys())
            return columns, [tuple(r) for r in rows]
        except Exception as e:
            raise RuntimeError(f"SQL execution error: {e}\nQuery: {sql}") from e
        finally:
            conn.close()

    def _format_results(self, columns: list[str], rows: list[tuple]) -> str:
        if not rows:
            return "No results found."
        header = " | ".join(columns)
        sep    = "-+-".join("-" * len(c) for c in columns)
        lines  = [header, sep]
        for row in rows:
            lines.append(" | ".join(str(v) if v is not None else "—" for v in row))
        return "\n".join(lines)

    def run(self, question: str) -> dict[str, str]:
        """
        Returns:
            {"answer": str, "sql": str, "raw_results": str}
        """
        # Step 1 – generate SQL
        sql = self.nl_to_sql.invoke({"schema": DB_SCHEMA, "question": question}).strip()
        # Strip accidental markdown fences
        sql = sql.replace("```sql", "").replace("```", "").strip()

        # Step 2 – execute
        columns, rows = self._run_query(sql)
        raw = self._format_results(columns, rows)

        # Step 3 – generate natural language answer
        answer = self.answer_chain.invoke({"question": question, "results": raw})

        return {"answer": answer, "sql": sql, "raw_results": raw}
