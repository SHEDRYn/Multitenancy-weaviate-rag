from datetime import datetime
from uuid import UUID
from pydantic import BaseModel


class QueryRequest(BaseModel):
    knowledge_base_id: str
    question: str


class QuerySource(BaseModel):
    doc_id: str
    filename: str
    page: int
    score: float


class QueryHistoryResponse(BaseModel):
    id: UUID
    query: str
    answer: str | None
    sources: list[QuerySource] | None
    llm_model: str | None
    tokens_used: int | None
    latency_ms: int | None
    created_at: datetime

    model_config = {"from_attributes": True}
