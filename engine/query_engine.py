from core.security import is_safe_sql, extract_sql

class QueryEngine:
    def __init__(self, db, sql_agent, insight_engine):
        self.db = db
        self.sql_agent = sql_agent
        self.insight_engine = insight_engine

    def run(self, question: str):
        raw_output = self.sql_agent.generate_sql(question)

        sql = extract_sql(raw_output)

        if not is_safe_sql(sql):
            return {"error": "Unsafe SQL detected"}

        result = self.db.run(sql)

        insights = self.insight_engine.generate(
            question, sql, result
        )

        return {
            "question": question,
            "sql": sql,
            "result": result,
            "insights": insights,
            "dashboard": {
                "type": "table",
                "data": result
            }
        }