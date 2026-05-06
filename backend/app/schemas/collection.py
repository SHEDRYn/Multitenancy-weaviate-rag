from datetime import datetime
from uuid import UUID
from pydantic import BaseModel


class KnowledgeBaseCreate(BaseModel):
    name: str
    description: str | None = None


class KnowledgeBaseUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class KnowledgeBaseResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    doc_count: int
    total_chunks: int
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
