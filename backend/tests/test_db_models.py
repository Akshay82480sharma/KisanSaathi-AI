"""Unit tests for KisanSaathi-AI SQLAlchemy 2.0 Async Models.

Tests model creation, unique constraints, foreign keys, cascading deletion,
JSON serialization, and transaction rollback using in-memory async SQLite.
"""

from __future__ import annotations

import uuid
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Conversation,
    Farmer,
    Feedback,
    Message,
    QueryLog,
)


@pytest.mark.asyncio
async def test_create_farmer_profile(async_db_session: AsyncSession) -> None:
    """Test inserting and retrieving a complete farmer profile."""
    farmer = Farmer(
        phone_number="+919876543210",
        name="राम कुमार",
        district="Varanasi",
        state="Uttar Pradesh",
        preferred_language="hi-IN",
        primary_crops=["wheat", "mustard"],
    )
    async_db_session.add(farmer)
    await async_db_session.flush()

    assert farmer.id is not None
    assert farmer.created_at is not None

    # Retrieve from DB
    stmt = select(Farmer).where(Farmer.phone_number == "+919876543210")
    result = await async_db_session.execute(stmt)
    retrieved = result.scalar_one()

    assert retrieved.name == "राम कुमार"
    assert retrieved.district == "Varanasi"
    assert retrieved.primary_crops == ["wheat", "mustard"]
    assert retrieved.preferred_language == "hi-IN"


@pytest.mark.asyncio
async def test_farmer_unique_phone_number(async_db_session: AsyncSession) -> None:
    """Phone number must enforce unique constraint."""
    f1 = Farmer(phone_number="+919999999999", name="Farmer 1")
    f2 = Farmer(phone_number="+919999999999", name="Farmer 2")

    async_db_session.add(f1)
    await async_db_session.flush()

    async_db_session.add(f2)
    with pytest.raises(IntegrityError):
        await async_db_session.flush()


@pytest.mark.asyncio
async def test_conversation_and_messages(async_db_session: AsyncSession) -> None:
    """Test conversation thread with linked messages and cited sources JSON."""
    farmer = Farmer(phone_number="+919111111111", name="सुरेश")
    async_db_session.add(farmer)
    await async_db_session.flush()

    conv = Conversation(
        farmer_id=farmer.id,
        session_id="browser-session-xyz",
    )
    async_db_session.add(conv)
    await async_db_session.flush()

    msg_user = Message(
        conversation_id=conv.id,
        role="user",
        content_text="मेरी गेहूं की फसल में पीले धब्बे हैं",
        audio_url="/audio/user_q1.wav",
        audio_duration_seconds=3.5,
    )
    msg_asst = Message(
        conversation_id=conv.id,
        role="assistant",
        content_text="यह पीले रतुआ के लक्षण हैं। प्रोपिकोनाज़ोल का छिड़काव करें।",
        audio_url="/audio/asst_r1.wav",
        audio_duration_seconds=5.2,
        cited_sources=[
            {"title": "ICAR Wheat Protection Manual", "authority": "ICAR", "year": 2024}
        ],
    )
    async_db_session.add_all([msg_user, msg_asst])
    await async_db_session.flush()

    # Query conversation with messages relationship
    stmt = select(Conversation).where(Conversation.id == conv.id)
    res = await async_db_session.execute(stmt)
    loaded_conv = res.scalar_one()

    assert len(loaded_conv.messages) == 2
    assert loaded_conv.messages[0].role == "user"
    assert loaded_conv.messages[1].role == "assistant"
    assert loaded_conv.messages[1].cited_sources[0]["authority"] == "ICAR"


@pytest.mark.asyncio
async def test_query_log_and_feedback(async_db_session: AsyncSession) -> None:
    """Test per-stage latency columns, safety flags, and feedback relationship."""
    conv = Conversation(session_id="anon-session-123")
    async_db_session.add(conv)
    await async_db_session.flush()

    msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content_text="सुरक्षित कीटनाशक का प्रयोग करें।",
    )
    async_db_session.add(msg)
    await async_db_session.flush()

    query_log = QueryLog(
        message_id=msg.id,
        query_text="কীটনাশক পরামর্শ",
        stt_latency_ms=210,
        rag_latency_ms=85,
        llm_latency_ms=450,
        tts_latency_ms=310,
        total_latency_ms=1055,
        safety_flag=True,
        blocked_substances=["Endosulfan"],
        escalated=True,
    )
    feedback = Feedback(
        message_id=msg.id,
        rating=5,
        comments="बहुत उपयोगी जानकारी मिली।",
    )
    async_db_session.add_all([query_log, feedback])
    await async_db_session.flush()

    # Query back
    stmt = select(QueryLog).where(QueryLog.message_id == msg.id)
    res = await async_db_session.execute(stmt)
    q_log = res.scalar_one()

    assert q_log.total_latency_ms == 1055
    assert q_log.safety_flag is True
    assert "Endosulfan" in q_log.blocked_substances
    assert q_log.escalated is True

    stmt_fb = select(Feedback).where(Feedback.message_id == msg.id)
    res_fb = await async_db_session.execute(stmt_fb)
    fb = res_fb.scalar_one()
    assert fb.rating == 5


@pytest.mark.asyncio
async def test_cascade_delete_conversation(async_db_session: AsyncSession) -> None:
    """Deleting conversation must cascade delete all associated messages and query logs."""
    conv = Conversation(session_id="cascade-test-session")
    async_db_session.add(conv)
    await async_db_session.flush()

    msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content_text="जांच उत्तर",
    )
    async_db_session.add(msg)
    await async_db_session.flush()

    q_log = QueryLog(message_id=msg.id, total_latency_ms=500)
    async_db_session.add(q_log)
    await async_db_session.flush()

    # Delete conversation
    await async_db_session.delete(conv)
    await async_db_session.flush()

    # Verify message and query_log are deleted
    stmt_m = select(Message).where(Message.id == msg.id)
    res_m = await async_db_session.execute(stmt_m)
    assert res_m.scalar_one_or_none() is None

    stmt_q = select(QueryLog).where(QueryLog.id == q_log.id)
    res_q = await async_db_session.execute(stmt_q)
    assert res_q.scalar_one_or_none() is None
