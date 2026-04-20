from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()

class QueryRequest(BaseModel):
    question: str

def create_routes(query_engine):

    @router.post("/query")
    def query(req: QueryRequest):
        return query_engine.run(req.question)

    return router