from sqlalchemy import create_engine
from langchain_community.utilities import SQLDatabase

class DBManager:
    def __init__(self, db_url: str):
        self.engine = create_engine(db_url)
        self.db = SQLDatabase.from_uri(db_url)

    def get_db(self):
        return self.db