import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import create_routes
from core.config import DATABASE_URL, LLM_PROVIDER, MODEL_NAME, PROVIDER_DEFAULTS
from core.db import DBManager
from core.llm import get_llm
from engine.insight_engine import InsightEngine
from engine.query_engine import QueryEngine
from engine.sql_agent import SQLAgent


import os
print("OPENAI/GEMINI KEY =", os.getenv("GOOGLE_API_KEY"))
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise all components once at startup and store on app.state."""

    db_manager = DBManager(DATABASE_URL)
    db         = db_manager.get_db()
    llm        = get_llm(provider=LLM_PROVIDER, model=MODEL_NAME)

    # Store metadata so GET /config can report what's active
    # app.state.db_dialect   = db_manager.dialect
    app.state.llm_provider = LLM_PROVIDER
    app.state.llm_model    = MODEL_NAME or PROVIDER_DEFAULTS.get(LLM_PROVIDER, "")

    app.state.query_engine = QueryEngine(
        db=db,
        sql_agent=SQLAgent(llm),
        insight_engine=InsightEngine(llm),
    )

    print(f"✅ NL Dashboard API ready.")
    print(f"   DB       : {DATABASE_URL}")
    print(f"   Provider : {LLM_PROVIDER}  model: {app.state.llm_model}")
    yield


app = FastAPI(
    title="NL Dashboard API",
    description="Natural language → SQL → Dashboard",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tighten in production
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes registered outside lifespan — required for FastAPI to see them
app.include_router(create_routes())


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)