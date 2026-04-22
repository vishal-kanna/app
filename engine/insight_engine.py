import json
import re


class InsightEngine:
    """
    Takes the SQL query result and generates:
    - A plain-English summary
    - Key insights (bullet points)
    - Anomalies / things to watch
    - A visualization spec (chart type, axes)
    """

    def __init__(self, llm):
        self.llm = llm

    def generate(self, question: str, sql: str, result) -> dict:
        # Safety: never send thousands of rows to the LLM
        result_for_prompt = self._truncate(result)

        prompt = f"""
You are a senior data analyst reviewing query results.

Question asked: {question}
SQL executed: {sql}
Query result: {result_for_prompt}

Analyse the data and return ONLY valid JSON — no markdown, no explanation:

{{
  "summary": "One or two sentence plain-English answer to the question.",
  "insights": [
    "Insight 1 — specific, actionable observation from the data",
    "Insight 2"
  ],
  "anomalies": [
    "Any outlier or unusual pattern worth flagging, or empty list if none"
  ],
  "visualization": {{
    "type": "bar_chart | line_chart | kpi | table",
    "x": "column_name",
    "y": "column_name",
    "title": "Descriptive chart title",
    "reason": "Why this chart type fits the data"
  }}
}}
"""
        raw = self.llm.invoke(prompt).content.strip()
        return self._safe_json(raw)

    def _truncate(self, result) -> str:
        """Send at most 10 sample rows + row count to keep prompt size manageable."""
        if isinstance(result, list) and len(result) > 20:
            sample = result[:10]
            return f"(showing 10 of {len(result)} total rows)\n{sample}"
        return str(result)

    def _safe_json(self, text: str) -> dict:
        text = re.sub(r"```(?:json)?", "", text).strip().rstrip("```").strip()

        try:
            return json.loads(text)
        except Exception:
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except Exception:
                    pass

        # Graceful fallback — return raw text as summary so UI still works
        return {
            "summary": text,
            "insights": [],
            "anomalies": [],
            "visualization": {},
        }