class InsightEngine:
    def __init__(self, llm):
        self.llm = llm

    def generate(self, question, sql, result):
        prompt = f"""
        You are a business analyst.

        Question: {question}
        SQL: {sql}
        Result: {result}

        Give:
        - short summary
        - insights
        - anomalies (if any)
        """

        return self.llm.invoke(prompt).content.strip()