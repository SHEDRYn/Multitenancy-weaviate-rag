from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import json

from app.core.deps import get_db, get_current_user
from app.schemas.query import QueryRequest, QueryHistoryResponse
from app.models.query_history import QueryHistory

router = APIRouter()


@router.post("/")
async def query_knowledge_base(
    request: QueryRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """RAG запрос → SSE streaming ответ с источниками."""
    from app.services.rag_service import query_rag

    async def generate():
        async for event in query_rag(
            org_id=str(current_user.organization_id),
            kb_id=request.knowledge_base_id,
            question=request.question,
            user_id=str(current_user.id),
            db=db,
        ):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",   # отключить буферизацию в Nginx
        },
    )


@router.get("/history", response_model=list[QueryHistoryResponse])
async def get_query_history(
    kb_id: str | None = None,
    limit: int = 20,
    offset: int = 0,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from uuid import UUID
    query = select(QueryHistory).where(
        QueryHistory.organization_id == current_user.organization_id
    )
    if kb_id:
        query = query.where(QueryHistory.knowledge_base_id == UUID(kb_id))
    query = query.order_by(QueryHistory.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    items = result.scalars().all()
    return [QueryHistoryResponse.model_validate(item) for item in items]
