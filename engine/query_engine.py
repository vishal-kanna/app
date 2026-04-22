import ast
import re
from decimal import Decimal
from datetime import date, datetime
from core.security import is_safe_sql


# ── Type coercion helpers ──────────────────────────────────────────────

def _coerce(value):
    """
    Convert DB-specific types that JSON / ast cannot handle natively.
      Decimal   → float
      date      → ISO string  "2024-01-15"
      datetime  → ISO string  "2024-01-15T10:30:00"
    Everything else passes through unchanged.
    """
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _sanitize_raw(raw: str) -> str:
    """
    Replace Decimal('...') / Decimal("...") tokens before passing the
    string to ast.literal_eval.

    PostgreSQL and MySQL drivers emit these when db.run() serialises
    NUMERIC / DECIMAL columns.

    Example:  [(Decimal('142000'),)]  →  [(142000,)]
    """
    return re.sub(
        r"Decimal\(['\"](\d[\d.]*?)['\"]\)",
        lambda m: m.group(1),
        raw,
    )


def _format_kpi_value(value) -> str:
    """
    Format a raw KPI value for human-readable display.
      142000.0  → "142,000"
      142000    → "142,000"
      0.857     → "0.857"
      "text"    → "text"  (unchanged)
    """
    try:
        f = float(value)
        # If it's a whole number show without decimals
        if f == int(f):
            return f"{int(f):,}"
        return f"{f:,.2f}"
    except (TypeError, ValueError):
        return str(value)


class QueryEngine:
    """
    Orchestrates the full pipeline:
      NL question → SQL → DB execution → insights → dashboard spec
    """

    def __init__(self, db, sql_agent, insight_engine):
        self.db             = db
        self.sql_agent      = sql_agent
        self.insight_engine = insight_engine

    # ------------------------------------------------------------------
    # MAIN ENTRY POINT
    # ------------------------------------------------------------------
    def run(self, question: str) -> dict:

        # 1. Generate SQL — pass db so agent gets full schema context
        raw_output = self.sql_agent.generate_sql(question, db=self.db)

        sql = raw_output.get("sql", "").strip()
        if not sql:
            return {"error": "No SQL was generated. Try rephrasing your question."}

        # 2. Safety check
        if not is_safe_sql(sql):
            return {
                "error": "Unsafe SQL detected (only SELECT queries are allowed).",
                "sql": sql,
            }

        # 3. Execute against DB
        try:
            raw_result = self.db.run(sql)
        except Exception as e:
            return {"error": f"Query execution failed: {str(e)}", "sql": sql}

        # 4. Parse result string → list of dicts with JSON-safe values
        result = self._parse_result(raw_result, sql)

        # 5. Generate insights
        try:
            insights = self.insight_engine.generate(question, sql, result)
        except Exception as e:
            insights = {
                "summary": f"Insight generation failed: {str(e)}",
                "insights": [],
                "anomalies": [],
                "visualization": {},
            }

        # 6. Resolve visualization spec
        viz_raw = (
            insights.get("visualization")
            or raw_output.get("visualization")
            or {}
        )
        viz = self._normalize_viz(viz_raw, result)

        # 7. Build dashboard
        dashboard = self._build_dashboard(result, viz, insights)

        return {
            "question":  question,
            "sql":       sql,
            "result":    result,
            "insights":  insights,
            "dashboard": dashboard,
        }

    def generate_dashboard(self, objective: str = "Auto-generate an executive operations dashboard") -> dict:
        """
        Plug-and-play dashboard bootstrap:
          schema -> widget SQL spec -> safe execution -> dashboard payload
        """
        raw_spec = self.sql_agent.generate_dashboard_spec(objective=objective, db=self.db)
        widgets_spec = raw_spec.get("widgets", []) if isinstance(raw_spec, dict) else []

        if not widgets_spec:
            return {
                "error": "Dashboard spec generation failed or returned no widgets.",
                "objective": objective,
                "spec": raw_spec,
            }

        rendered_widgets = []
        executed_count = 0

        for idx, spec in enumerate(widgets_spec[:7]):
            sql = str(spec.get("sql", "")).strip()
            w_type = spec.get("type", "table")
            title = spec.get("title", f"Widget {idx + 1}")
            fields = spec.get("fields", {}) if isinstance(spec.get("fields"), dict) else {}

            if not sql:
                rendered_widgets.append({
                    "type": "insight_card",
                    "title": title,
                    "data": ["Skipped: no SQL provided in generated spec."],
                    "meta": {
                        "confidence": spec.get("confidence", 0.0),
                        "notes": spec.get("notes", []),
                    },
                })
                continue

            if not is_safe_sql(sql):
                rendered_widgets.append({
                    "type": "insight_card",
                    "title": title,
                    "data": ["Skipped: unsafe SQL detected in generated widget."],
                    "sql": sql,
                    "meta": {
                        "confidence": spec.get("confidence", 0.0),
                        "notes": spec.get("notes", []),
                    },
                })
                continue

            try:
                raw_result = self.db.run(sql)
                result = self._parse_result(raw_result, sql)
                viz = self._normalize_viz(
                    {
                        "type": w_type,
                        "x": fields.get("x"),
                        "y": fields.get("y"),
                        "title": title,
                    },
                    result,
                )

                widget = {
                    "type": viz["type"],
                    "title": title,
                    "data": result,
                    "mapping": {
                        "x": viz.get("x"),
                        "y": viz.get("y"),
                    },
                    "sql": sql,
                    "meta": {
                        "confidence": spec.get("confidence", 0.0),
                        "notes": spec.get("notes", []),
                    },
                }

                if self._is_single_value(result):
                    raw_val = list(result[0].values())[0]
                    widget["type"] = "kpi"
                    widget["value"] = _format_kpi_value(raw_val)
                    widget["raw_value"] = raw_val

                rendered_widgets.append(widget)
                executed_count += 1
            except Exception as e:
                rendered_widgets.append({
                    "type": "insight_card",
                    "title": title,
                    "data": [f"Execution failed: {str(e)}"],
                    "sql": sql,
                    "meta": {
                        "confidence": spec.get("confidence", 0.0),
                        "notes": spec.get("notes", []),
                    },
                })

        return {
            "objective": objective,
            "intent": raw_spec.get("intent", "Auto-generated dashboard"),
            "assumptions": raw_spec.get("assumptions", []),
            "globalFilters": raw_spec.get("globalFilters", []),
            "risks": raw_spec.get("risks", []),
            "nextPrompts": raw_spec.get("nextPrompts", []),
            "dashboard": {"widgets": rendered_widgets},
            "stats": {
                "widgets_requested": min(len(widgets_spec), 7),
                "widgets_executed": executed_count,
            },
        }

    # ------------------------------------------------------------------
    # RESULT PARSING
    # ------------------------------------------------------------------
    def _parse_result(self, raw: str, sql: str) -> list:
        """
        db.run() returns a plain string — convert to list of dicts.

        Strategy:
          1. Strip Decimal('...') wrappers with regex
          2. ast.literal_eval the cleaned string
          3. Fetch column names via a direct SQLAlchemy query
             (more reliable than wrapping in a subquery)
          4. Map tuples → dicts; coerce all values to JSON-safe types
        """
        try:
            cleaned = _sanitize_raw(raw)
            rows = ast.literal_eval(cleaned)

            if not rows:
                return []

            # Some drivers return a bare tuple for single-row results
            if isinstance(rows, tuple):
                rows = [rows]

            # Already dicts (some drivers / LangChain versions do this)
            if rows and isinstance(rows[0], dict):
                return [{k: _coerce(v) for k, v in row.items()} for row in rows]

            # Tuples — coerce values first, then attach column names
            rows = [tuple(_coerce(v) for v in row) for row in rows]

            col_names = self._get_column_names(sql)

            if col_names and len(col_names) == len(rows[0]):
                return [dict(zip(col_names, row)) for row in rows]

            # Fallback: positional keys col_0, col_1 …
            return [
                {f"col_{i}": v for i, v in enumerate(row)}
                for row in rows
            ]

        except Exception:
            # Last resort — return raw string so UI doesn't crash entirely
            return [{"result": str(raw)}]

    def _get_column_names(self, sql: str) -> list:
        """
        Extract column names by executing the query with LIMIT 0.

        Tries two strategies:
          1. Subquery wrap:  SELECT * FROM (...) AS _q LIMIT 0
          2. Direct execute: run the original SQL, read cursor.description
        Falls back to [] if both fail.
        """
        from sqlalchemy import text

        # Strategy 1: subquery (works on most DBs including PostgreSQL)
        try:
            with self.db._engine.connect() as conn:
                wrapped = f"SELECT * FROM ({sql}) AS _q LIMIT 0"
                cursor  = conn.execute(text(wrapped))
                return list(cursor.keys())
        except Exception:
            pass

        # Strategy 2: run the real query, read description, discard rows
        try:
            with self.db._engine.connect() as conn:
                cursor = conn.execute(text(sql))
                return list(cursor.keys())
        except Exception:
            pass

        return []

    # ------------------------------------------------------------------
    # VISUALIZATION NORMALIZATION
    # ------------------------------------------------------------------
    def _normalize_viz(self, viz: dict, result: list) -> dict:
        if not isinstance(viz, dict):
            viz = {}

        columns = list(result[0].keys()) if result else []

        return {
            "type":  viz.get("type")  or self._infer_chart(result),
            "x":     viz.get("x")     or (columns[0] if columns else None),
            "y":     viz.get("y")     or (columns[1] if len(columns) > 1 else None),
            "title": viz.get("title") or "Query Result",
        }

    # ------------------------------------------------------------------
    # DASHBOARD BUILDER
    # ------------------------------------------------------------------
    def _build_dashboard(self, result: list, viz: dict, insights: dict) -> dict:
        widgets = []

        # KPI card for single-value results
        if self._is_single_value(result):
            raw_val = list(result[0].values())[0]
            widgets.append({
                "type":  "kpi",
                "title": insights.get("summary", "Result"),
                # Store both: formatted for display, raw for downstream use
                "value":     _format_kpi_value(raw_val),
                "raw_value": raw_val,
            })

        # Main chart widget
        widgets.append({
            "type":    viz["type"],
            "title":   viz.get("title", "Chart"),
            "data":    result,
            "mapping": {
                "x": viz.get("x"),
                "y": viz.get("y"),
            },
        })

        # AI insight bullets
        if insights.get("insights"):
            widgets.append({
                "type":  "insight_card",
                "title": "Key Insights",
                "data":  insights["insights"],
            })

        # Anomaly card
        if insights.get("anomalies"):
            widgets.append({
                "type":  "insight_card",
                "title": "Anomalies / Watch Out",
                "data":  insights["anomalies"],
            })

        # Full data table for larger result sets
        if len(result) > 10:
            widgets.append({
                "type":  "table",
                "title": "Raw Data",
                "data":  result,
            })

        return {"widgets": widgets}

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------
    def _infer_chart(self, result: list) -> str:
        if not result:
            return "table"
        cols  = list(result[0].keys())
        lower = [c.lower() for c in cols]

        if len(cols) == 1:
            return "kpi"
        if any(
            kw in c
            for c in lower
            for kw in ("date", "time", "week", "month", "year", "day")
        ):
            return "line_chart"
        if len(cols) == 2:
            return "bar_chart"
        return "table"

    def _is_single_value(self, result: list) -> bool:
        return (
            isinstance(result, list)
            and len(result) == 1
            and isinstance(result[0], dict)
            and len(result[0]) == 1
        )