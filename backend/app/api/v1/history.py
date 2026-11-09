"""Farmer Profile & Conversation History Router.

Provides chronological session history retrieval, message transcripts,
and pagination across conversations.
"""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Conversation, Farmer, Message
from app.db.session import get_db

logger = logging.getLogger("kisansaathi.api.history")

router = APIRouter()


class MessageRecord(BaseModel):
    id: str
    role: str
    content: str
    query: Optional[str] = None
    reply: Optional[str] = None
    timestamp: str


class ConversationSummary(BaseModel):
    id: str
    conversation_id: str
    title: str
    created_at: str
    messages: List[MessageRecord]


class HistoryResponse(BaseModel):
    farmer_id: str
    total_conversations: int
    conversations: List[ConversationSummary]


@router.get("", response_model=HistoryResponse, summary="Get farmer conversation history")
async def get_history(
    farmer_id: str = Query(..., description="Farmer ID or UUID"),
    limit: int = Query(10, ge=1, le=100, description="Page limit"),
    offset: int = Query(0, ge=0, description="Page offset"),
    db: AsyncSession = Depends(get_db),
) -> HistoryResponse:
    """Retrieve paginated chronological conversation sessions for a farmer."""
    total_count = 0
    conversations = []
    try:
        farmer_uuid = uuid.UUID(farmer_id)
    except ValueError:
        farmer_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, farmer_id)

    try:
        count_stmt = select(func.count(Conversation.id)).where(Conversation.farmer_id == farmer_uuid)
        count_res = await db.execute(count_stmt)
        total_count = count_res.scalar_one() or 0

        conv_stmt = (
            select(Conversation)
            .where(Conversation.farmer_id == farmer_uuid)
            .options(selectinload(Conversation.messages))
            .order_by(Conversation.started_at.desc())
            .offset(offset)
            .limit(limit)
        )
        res = await db.execute(conv_stmt)
        conversations = res.scalars().all()
    except Exception as exc:
        logger.debug("Database query error in get_history: %s", exc)

    summaries: List[ConversationSummary] = []
    for conv in conversations:
        msg_records: List[MessageRecord] = []
        for msg in sorted(conv.messages, key=lambda m: m.timestamp):
            msg_records.append(
                MessageRecord(
                    id=str(msg.id),
                    role=msg.role,
                    content=msg.content_text,
                    query=msg.content_text if msg.role == "user" else None,
                    reply=msg.content_text if msg.role == "assistant" else None,
                    timestamp=msg.timestamp.isoformat(),
                )
            )

        summaries.append(
            ConversationSummary(
                id=str(conv.id),
                conversation_id=str(conv.id),
                title=getattr(conv, "title", None) or "कृषि परामर्श सत्र",
                created_at=conv.started_at.isoformat(),
                messages=msg_records,
            )
        )

    return HistoryResponse(
        farmer_id=farmer_id,
        total_conversations=total_count,
        conversations=summaries,
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationSummary)
async def get_conversation(
    conversation_id: str = Path(..., description="UUID of conversation"),
    db: AsyncSession = Depends(get_db),
) -> ConversationSummary:
    """Fetch single conversation thread with messages."""
    conv = None
    try:
        conv_uuid = uuid.UUID(conversation_id)
    except ValueError:
        conv_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, conversation_id)

    try:
        stmt = (
            select(Conversation)
            .where(Conversation.id == conv_uuid)
            .options(selectinload(Conversation.messages))
        )
        res = await db.execute(stmt)
        conv = res.scalar_one_or_none()
    except Exception as exc:
        logger.debug("Database query error in get_conversation: %s", exc)

    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation '{conversation_id}' not found",
        )

    msg_records: List[MessageRecord] = []
    for msg in sorted(conv.messages, key=lambda m: m.timestamp):
        msg_records.append(
            MessageRecord(
                id=str(msg.id),
                role=msg.role,
                content=msg.content_text,
                query=msg.content_text if msg.role == "user" else None,
                reply=msg.content_text if msg.role == "assistant" else None,
                timestamp=msg.timestamp.isoformat(),
            )
        )

    return ConversationSummary(
        id=str(conv.id),
        conversation_id=str(conv.id),
        title=getattr(conv, "title", None) or "कृषि परामर्श सत्र",
        created_at=conv.started_at.isoformat(),
        messages=msg_records,
    )


@router.get("/farmers/{farmer_id}", summary="Get farmer profile and conversation list")
async def get_farmer_history(
    farmer_id: str = Path(..., description="UUID or ID of farmer"),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Retrieve farmer profile details, primary crops, and past conversation count."""
    farmer = None
    total_convs = 0
    try:
        farmer_uuid = uuid.UUID(farmer_id)
    except ValueError:
        farmer_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, farmer_id)

    try:
        stmt = select(Farmer).where(Farmer.id == farmer_uuid)
        res = await db.execute(stmt)
        farmer = res.scalar_one_or_none()

        count_stmt = select(func.count(Conversation.id)).where(Conversation.farmer_id == farmer_uuid)
        count_res = await db.execute(count_stmt)
        total_convs = count_res.scalar_one() or 0
    except Exception as exc:
        logger.debug("Database query error in get_farmer_history: %s", exc)

    if not farmer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farmer '{farmer_id}' not found",
        )

    return {
        "farmer_id": str(farmer.id),
        "name": farmer.name,
        "phone_number": farmer.phone_number,
        "district": farmer.district or "",
        "state": farmer.state or "",
        "crops": farmer.primary_crops or [],
        "conversations_count": total_convs,
    }
