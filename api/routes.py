"""
API routes.

Endpoints:
    GET  /health          — liveness check
    GET  /config          — return current DB dialect + LLM provider
    POST /config          — switch DB URL and/or LLM provider at runtime
    POST /query           — run a natural-language question
"""

from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel
from typing import Optional

from core.db import DBManager
from core.llm import get_llm
from core.config import SUPPORTED_PROVIDERS, SUPPORTED_DB_DIALECTS
from engine.sql_agent import SQLAgent
from engine.insight_engine import InsightEngine
from engine.query_engine import QueryEngine


# ── Request / response models ──────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str


class DashboardGenerateRequest(BaseModel):
    objective: Optional[str] = "Auto-generate an executive operations dashboard"


class ConfigRequest(BaseModel):
    db_url:   Optional[str] = None   # e.g. "postgresql://user:pass@host/db"
    provider: Optional[str] = None   # "gemini" | "openai" | "anthropic" | "ollama"
    model:    Optional[str] = None   # optional model name override


class ConfigResponse(BaseModel):
    db_dialect:   str
    llm_provider: str
    llm_model:    str
    message:      str


# ── Router factory ─────────────────────────────────────────────────────

def create_routes() -> APIRouter:
    router = APIRouter()

    # ── Health ─────────────────────────────────────────────────────────
    @router.get("/health")
    def health():
        return {"status": "ok"}

    # ── Get current config ─────────────────────────────────────────────
    @router.get("/config", response_model=ConfigResponse)
    def get_config(request: Request):
        state = request.app.state
        return ConfigResponse(
            db_dialect=getattr(state, "db_dialect", "unknown"),
            llm_provider=getattr(state, "llm_provider", "unknown"),
            llm_model=getattr(state, "llm_model", "unknown"),
            message="Current configuration",
        )

    # ── Switch DB and/or LLM at runtime ────────────────────────────────
    @router.post("/config", response_model=ConfigResponse)
    def set_config(req: ConfigRequest, request: Request):
        state   = request.app.state
        changed = []

        # ── Validate provider early before touching anything ───────────
        if req.provider and req.provider.lower() not in SUPPORTED_PROVIDERS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported provider '{req.provider}'. "
                       f"Choose from: {', '.join(SUPPORTED_PROVIDERS)}",
            )

        # ── Switch DB ──────────────────────────────────────────────────
        try:
            new_db_manager = DBManager(req.db_url) if req.db_url else None
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"Could not connect to database: {str(e)}"
            )

        # ── Switch LLM ─────────────────────────────────────────────────
        try:
            new_llm = (
                get_llm(provider=req.provider, model=req.model or "")
                if req.provider
                else None
            )
        except (ValueError, ImportError) as e:
            raise HTTPException(status_code=400, detail=str(e))

        # ── Apply changes — only if both validated successfully ─────────
        if new_db_manager:
            new_db = new_db_manager.get_db()
            state.db_dialect = new_db_manager.dialect
            changed.append(f"DB → {req.db_url}")
        else:
            new_db = state.query_engine.db  # keep existing

        if new_llm:
            state.llm_provider = req.provider
            state.llm_model    = req.model or ""
            changed.append(f"LLM → {req.provider}")
        else:
            new_llm = state.query_engine.sql_agent.llm  # keep existing

        # ── Rebuild engine with new components ─────────────────────────
        state.query_engine = QueryEngine(
            db=new_db,
            sql_agent=SQLAgent(new_llm),
            insight_engine=InsightEngine(new_llm),
        )

        return ConfigResponse(
            db_dialect=state.db_dialect,
            llm_provider=state.llm_provider,
            llm_model=state.llm_model,
            message="Updated: " + (", ".join(changed) if changed else "nothing changed"),
        )

    # ── Query ──────────────────────────────────────────────────────────
    @router.post("/query")
    def query(req: QueryRequest, request: Request):
        return request.app.state.query_engine.run(req.question)

    # ── Dashboard bootstrap (plug-and-play) ───────────────────────────
    @router.post("/dashboard/generate")
    def generate_dashboard(req: DashboardGenerateRequest, request: Request):
        objective = (req.objective or "Auto-generate an executive operations dashboard").strip()
        return request.app.state.query_engine.generate_dashboard(objective=objective)

    return router