from langchain_community.utilities import SQLDatabase
from core.config import DATABASE_URL


class DBManager:
    def __init__(self, db_url: str = DATABASE_URL):
        # SQLDatabase creates its own engine internally — no need for a separate one
        self.db = SQLDatabase.from_uri(db_url)

    def get_db(self) -> SQLDatabase:
        return self.db