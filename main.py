from fastapi import FastAPI
from api.routes import create_routes

from core.db import DBManager
from core.llm import get_llm

from engine.query_engine import QueryEngine
from engine.sql_agent import SQLAgent
from engine.insight_engine import InsightEngine

app = FastAPI()

query_engine = None

@app.on_event("startup")
def startup():

    global query_engine

    db = DBManager(
        "postgresql://postgres:Kanna_1729@localhost:5432/analyticsdb"
    ).get_db()

    llm = get_llm()

    sql_agent = SQLAgent(llm)
    insight_engine = InsightEngine(llm)

    query_engine = QueryEngine(
        db=db,
        sql_agent=sql_agent,
        insight_engine=insight_engine
    )

    router = create_routes(query_engine)
    app.include_router(router)