class SQLAgent:
    def __init__(self, llm):
        self.llm = llm

    def generate_sql(self, question: str):
        prompt = f"""
        Convert this question into a valid SQL query.

        Rules:
        - Only return SQL
        - No explanation

        Question: {question}
        """

        return self.llm.invoke(prompt).content.strip()