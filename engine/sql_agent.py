import json
import re


class SQLAgent:
    """
    Converts a natural-language question into SQL + visualization intent.

    Schema is injected at call time via db.get_table_info() so the LLM
    knows exactly which tables and columns exist — no guessing.
    """

    def __init__(self, llm):
        self.llm = llm

    def generate_sql(self, question: str, db=None) -> dict:
        schema_context = ""
        if db:
            try:
                schema_context = db.get_table_info()
            except Exception as e:
                schema_context = f"(schema unavailable: {e})"

        prompt = f"""
You are a senior data analyst. You have access to the following database schema:

{schema_context}

Your job:
1. Write a valid SQL SELECT query that answers the question.
2. Decide the best visualization type for the result.

Rules:
- Only SELECT queries — never INSERT, UPDATE, DELETE, DROP, etc.
- Use ONLY the table names and column names shown in the schema above.
- No markdown, no explanation — return ONLY valid JSON.

Return this exact JSON structure:
{{
  "sql": "SELECT ...",
  "visualization": {{
    "type": "bar_chart | line_chart | kpi | table",
    "x": "column_name_for_x_axis",
    "y": "column_name_for_y_axis",
    "reason": "one sentence why this chart type fits"
  }}
}}

Question: {question}
"""
        raw = self.llm.invoke(prompt).content.strip()
        return self._safe_json(raw)

    def generate_dashboard_spec(self, objective: str, db=None) -> dict:
        """
        Build a first-version dashboard plan from schema + objective.

        Returns JSON with 3-7 widgets. Each widget must include SQL and
        minimal field mappings so the frontend can render it directly.
        """
        schema_context = ""
        if db:
            try:
                schema_context = db.get_table_info()
            except Exception as e:
                schema_context = f"(schema unavailable: {e})"

        prompt = f"""
You are a senior analytics engineer building a plug-and-play dashboard.

Database schema:
{schema_context}

Dashboard objective:
{objective}

Task:
1. Propose 3 to 7 dashboard widgets for daily or weekly reviews.
2. Each widget must include a valid SQL SELECT query.
3. Prefer these widget types: kpi, line_chart, bar_chart, table.

Rules:
- Only SELECT queries. Never INSERT/UPDATE/DELETE/DDL.
- Use only tables/columns present in schema.
- No markdown, no explanation outside JSON.
- Avoid SELECT *; use explicit columns.
- Add sensible LIMIT for table widgets.

Return ONLY valid JSON in this exact shape:
{{
  "intent": "short description",
  "assumptions": ["assumption 1"],
  "globalFilters": ["date_range", "region"],
  "widgets": [
    {{
      "title": "Revenue Trend",
      "type": "line_chart",
      "sql": "SELECT ...",
      "fields": {{"x": "order_date", "y": "revenue"}},
      "confidence": 0.85,
      "notes": ["optional note"]
    }}
  ],
  "risks": ["possible duplicate joins"],
  "nextPrompts": ["follow-up prompt 1", "follow-up prompt 2"]
}}
"""
        raw = self.llm.invoke(prompt).content.strip()
        return self._safe_json(raw)

    def _safe_json(self, text: str) -> dict:
        # Strip markdown code fences if present
        text = re.sub(r"```(?:json)?", "", text).strip().rstrip("```").strip()

        try:
            return json.loads(text)
        except Exception:
            # Try to extract the first JSON object from the text
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except Exception:
                    pass

        return {"sql": "", "visualization": {}}