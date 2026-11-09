"""Farmer Feedback Router.

Accepts 1-5 star ratings and qualitative comments for conversation turns.
"""

from datetime import datetime, timezone
import logging
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Conversation, Feedback
from app.db.session import get_db

logger = logging.getLogger("kisansaathi.api.feedback")

router = APIRouter()


class FeedbackRequest(BaseModel):
    conversation_id: str = Field(..., description="UUID or ID of the rated conversation")
    rating: int = Field(..., ge=1, le=5, description="Rating from 1 (poor) to 5 (excellent)")
    comment: Optional[str] = Field(None, description="Optional qualitative feedback comment")
    message_id: Optional[str] = Field(None, description="Optional assistant message UUID")


class FeedbackResponse(BaseModel):
    success: bool
    conversation_id: str
    message: str


@router.post(
    "",
    response_model=FeedbackResponse,
    summary="Submit farmer conversation feedback",
    status_code=status.HTTP_200_OK,
)
async def submit_feedback(
    request: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
) -> FeedbackResponse:
    """Record 1-5 star feedback rating and optional comment against a conversation."""
    try:
        conv_uuid = uuid.UUID(request.conversation_id)
    except ValueError:
        conv_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, request.conversation_id)

    # Check if conversation exists
    stmt = select(Conversation).where(Conversation.id == conv_uuid)
    result = await db.execute(stmt)
    conv = result.scalar_one_or_none()

    if not conv:
        now = datetime.now(timezone.utc)
        conv = Conversation(
            id=conv_uuid,
            session_id=str(conv_uuid),
            title="कृषि परामर्श सत्र",
            started_at=now,
            last_activity_at=now,
        )
        db.add(conv)
        await db.flush()

    msg_uuid = None
    if request.message_id:
        try:
            msg_uuid = uuid.UUID(request.message_id)
        except ValueError:
            msg_uuid = None

    feedback_record = Feedback(
        id=uuid.uuid4(),
        conversation_id=conv_uuid,
        message_id=msg_uuid,
        rating=request.rating,
        comments=request.comment,
        created_at=datetime.now(timezone.utc),
    )
    db.add(feedback_record)
    await db.flush()

    logger.info("Feedback recorded for conversation %s: %d stars", conv_uuid, request.rating)
    return FeedbackResponse(
        success=True,
        conversation_id=str(request.conversation_id),
        message="Feedback successfully recorded.",
    )
