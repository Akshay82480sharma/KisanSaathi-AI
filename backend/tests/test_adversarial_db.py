"""Adversarial stress and edge-case test suite for KisanSaathi-AI database.

Empirically tests:
1. Concurrency & Transactions: Multi-transaction race conditions and bulk concurrent commits.
2. Transaction Rollback & Connection Leaks: Repeated unhandled exceptions in get_db() scoping.
3. Foreign Key Integrity & Deep Cascades: Cascade deletions, orphan rejection, and SQLite pragma behavior.
4. Payload & Type Edge Cases: 25k+ char payloads, malformed JSON structures, and bounds checking.
"""

from __future__ import annotations

import asyncio
import os
import tempfile
import uuid
from typing import Any, Dict, List

import pytest
import pytest_asyncio
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool, StaticPool

from app.db.models import (
    Base,
    Conversation,
    Farmer,
    Feedback,
    Message,
    QueryLog,
)
import app.db.session as db_session


# ==============================================================================
# Fixtures for Adversarial Tests
# ==============================================================================

@pytest_asyncio.fixture
async def adv_engine() -> AsyncEngine:
    """Create a dedicated in-memory engine with SQLite foreign keys explicitly enabled."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.execute(text("PRAGMA foreign_keys = ON;"))
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def adv_session_factory(adv_engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Sessionmaker bound to adv_engine."""
    return async_sessionmaker(
        bind=adv_engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )


# ==============================================================================
# 1. Concurrency & Transactions
# ==============================================================================

@pytest.mark.asyncio
async def test_adversarial_concurrent_transactions(
    adv_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Execute multiple concurrent async transactions inserting full relational trees.

    Validates that concurrent operations commit without deadlocks or corrupted state.
    """
    concurrency_count = 20

    async def create_farmer_thread(idx: int) -> uuid.UUID:
        async with adv_session_factory() as session:
            farmer = Farmer(
                phone_number=f"+91980000{idx:04d}",
                name=f"किसान_{idx}",
                district="वाराणसी",
                state="उत्तर प्रदेश",
                primary_crops=["धान", "गेहूं"],
            )
            session.add(farmer)
            await session.flush()

            conv = Conversation(
                farmer_id=farmer.id,
                session_id=f"session-concurrent-{idx}",
            )
            session.add(conv)
            await session.flush()

            msg_user = Message(
                conversation_id=conv.id,
                role="user",
                content_text=f"फसल प्रश्न {idx}",
                audio_duration_seconds=2.4,
            )
            session.add(msg_user)
            await session.flush()

            msg_asst = Message(
                conversation_id=conv.id,
                role="assistant",
                content_text=f"फसल उत्तर {idx}",
                audio_duration_seconds=4.1,
                cited_sources=[{"title": f"ICAR Advisory {idx}", "year": 2024}],
            )
            session.add(msg_asst)
            await session.flush()

            query_log = QueryLog(
                message_id=msg_asst.id,
                query_text=f"फसल प्रश्न {idx}",
                stt_latency_ms=150,
                rag_latency_ms=70,
                llm_latency_ms=350,
                tts_latency_ms=220,
                total_latency_ms=790,
            )
            session.add(query_log)

            await session.commit()
            return farmer.id

    # Run all 20 concurrent transactions
    farmer_ids = await asyncio.gather(*(create_farmer_thread(i) for i in range(concurrency_count)))

    assert len(farmer_ids) == concurrency_count
    assert len(set(farmer_ids)) == concurrency_count

    # Verify counts in database
    async with adv_session_factory() as verify_session:
        farmer_count = await verify_session.scalar(select(func.count(Farmer.id)))
        conv_count = await verify_session.scalar(select(func.count(Conversation.id)))
        msg_count = await verify_session.scalar(select(func.count(Message.id)))
        qlog_count = await verify_session.scalar(select(func.count(QueryLog.id)))

        assert farmer_count == concurrency_count
        assert conv_count == concurrency_count
        assert msg_count == concurrency_count * 2
        assert qlog_count == concurrency_count


@pytest.mark.asyncio
async def test_adversarial_concurrent_unique_phone_race_multiconnection() -> None:
    """Multiple concurrent transactions competing to register the exact same phone number.

    Using NullPool with a temporary SQLite database (simulating multi-connection production behavior).
    Exactly one must succeed, while all other concurrent attempts must be rejected
    via IntegrityError without leaving dangling connections, deadlocking, or corrupting state.
    """
    db_file = os.path.join(tempfile.gettempdir(), f"test_adv_race_{uuid.uuid4().hex}.db")
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 30},
        poolclass=NullPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )

    contenders = 5
    target_phone = "+919999988888"

    async def try_register(idx: int) -> str:
        async with session_factory() as session:
            try:
                f = Farmer(phone_number=target_phone, name=f"Contender {idx}")
                session.add(f)
                await session.commit()
                return "SUCCESS"
            except IntegrityError:
                await session.rollback()
                return "INTEGRITY_ERROR"
            except Exception as exc:
                await session.rollback()
                return f"OTHER_ERROR: {type(exc).__name__}"

    results = await asyncio.gather(*(try_register(i) for i in range(contenders)))

    successes = [r for r in results if r == "SUCCESS"]
    integrity_errors = [r for r in results if r == "INTEGRITY_ERROR"]

    assert len(successes) == 1, f"Expected exactly 1 success, got {len(successes)}: {results}"
    assert len(integrity_errors) == contenders - 1, f"Expected {contenders - 1} integrity errors, got {results}"

    # Verify single record in DB
    async with session_factory() as session:
        farmers = (await session.execute(select(Farmer).where(Farmer.phone_number == target_phone))).scalars().all()
        assert len(farmers) == 1

    await engine.dispose()
    if os.path.exists(db_file):
        try:
            os.remove(db_file)
        except OSError:
            pass


# ==============================================================================
# 2. Transaction Rollback & Connection Leak Testing
# ==============================================================================

@pytest.mark.asyncio
async def test_adversarial_repeated_rollback_no_connection_leak(
    adv_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Trigger unhandled exceptions inside get_db() across 50 iterations.

    Asserts:
    1. Partial state is completely rolled back (no phantom data).
    2. Connection pool remains healthy and operational (zero connection leak).
    """
    custom_session_factory = async_sessionmaker(
        bind=adv_engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )
    monkeypatch.setattr(db_session, "async_session_factory", custom_session_factory)

    iterations = 50

    for i in range(iterations):
        with pytest.raises(RuntimeError, match=f"Simulated fault {i}"):
            async for session in db_session.get_db():
                f = Farmer(phone_number=f"+91910000{i:04d}", name=f"Ghost Farmer {i}")
                session.add(f)
                await session.flush()
                # Partial write done, now crash
                raise RuntimeError(f"Simulated fault {i}")

    # Check that zero ghost farmers were committed
    async with custom_session_factory() as session:
        count = await session.scalar(select(func.count(Farmer.id)).where(Farmer.name.like("Ghost Farmer%")))
        assert count == 0

    # Verify engine health probe succeeds after 50 consecutive faults
    health = await db_session.check_db_health(adv_engine)
    assert health is True


@pytest.mark.asyncio
async def test_adversarial_get_db_commit_integrity_error_handling(
    adv_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When session.commit() inside get_db() triggers IntegrityError, it must rollback cleanly."""
    custom_session_factory = async_sessionmaker(
        bind=adv_engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )
    monkeypatch.setattr(db_session, "async_session_factory", custom_session_factory)

    # Pre-insert a farmer
    async with custom_session_factory() as session:
        f = Farmer(phone_number="+918000000001", name="Original Farmer")
        session.add(f)
        await session.commit()

    # Now use get_db() to add duplicate without flushing; commit in get_db() will raise IntegrityError
    with pytest.raises(IntegrityError):
        async for session in db_session.get_db():
            dup = Farmer(phone_number="+918000000001", name="Duplicate Farmer")
            session.add(dup)

    # Engine must still be healthy
    assert await db_session.check_db_health(adv_engine) is True


# ==============================================================================
# 3. Foreign Key Integrity & Deep Cascade Deletion
# ==============================================================================

@pytest.mark.asyncio
async def test_adversarial_orphaned_message_rejection_with_fk_pragma(
    adv_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Inserting a Message with a non-existent conversation_id must fail when FK is active."""
    async with adv_session_factory() as session:
        await session.execute(text("PRAGMA foreign_keys = ON;"))
        orphan_conv_id = uuid.uuid4()
        orphan_msg = Message(
            conversation_id=orphan_conv_id,
            role="user",
            content_text="अनाथ संदेश",
        )
        session.add(orphan_msg)

        # In an engine enforcing foreign keys, flush or commit must raise IntegrityError
        with pytest.raises(IntegrityError):
            await session.flush()


@pytest.mark.asyncio
async def test_adversarial_sqlite_default_fk_gap_empirical_proof() -> None:
    """Empirical proof: Default SQLite connections without PRAGMA foreign_keys=ON silently permit orphan records.

    This test demonstrates why connection-level PRAGMA configuration or PostgreSQL is mandatory
    for physical foreign key enforcement.
    """
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession)
    orphan_id = uuid.uuid4()

    async with session_factory() as session:
        # Notice: No PRAGMA foreign_keys = ON was executed
        orphan_msg = Message(
            conversation_id=orphan_id,  # Non-existent conversation
            role="user",
            content_text="अनाथ संदेश बिना प्राग्मा",
        )
        session.add(orphan_msg)
        await session.commit()

    # In default SQLite, this orphan was accepted
    async with session_factory() as session:
        res = (await session.execute(select(Message).where(Message.conversation_id == orphan_id))).scalar_one_or_none()
        assert res is not None, "Demonstrated: SQLite default allows orphan records when PRAGMA foreign_keys is not active"

    await engine.dispose()


@pytest.mark.asyncio
async def test_adversarial_deep_cascade_deletion(
    adv_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Deleting a Farmer must cascade through Conversations -> Messages -> QueryLogs & Feedback."""
    async with adv_session_factory() as session:
        # Create 1 Farmer
        farmer = Farmer(
            phone_number="+917000000001",
            name="कैस्केड परीक्षण किसान",
        )
        session.add(farmer)
        await session.flush()

        # Create 2 Conversations
        conv1 = Conversation(farmer_id=farmer.id, session_id="sess-casc-1")
        conv2 = Conversation(farmer_id=farmer.id, session_id="sess-casc-2")
        session.add_all([conv1, conv2])
        await session.flush()

        # Create 2 Messages per conversation (4 total)
        msgs: List[Message] = []
        for c in (conv1, conv2):
            for r in ("user", "assistant"):
                m = Message(conversation_id=c.id, role=r, content_text=f"Msg {r} in {c.session_id}")
                session.add(m)
                msgs.append(m)
        await session.flush()

        # Create QueryLog and Feedback for each assistant message
        asst_msgs = [m for m in msgs if m.role == "assistant"]
        qlogs: List[QueryLog] = []
        fbs: List[Feedback] = []
        for am in asst_msgs:
            ql = QueryLog(message_id=am.id, total_latency_ms=650)
            fb = Feedback(message_id=am.id, rating=5)
            session.add_all([ql, fb])
            qlogs.append(ql)
            fbs.append(fb)
        await session.commit()

        # Store IDs for verification
        farmer_id = farmer.id
        conv_ids = [conv1.id, conv2.id]
        msg_ids = [m.id for m in msgs]
        qlog_ids = [ql.id for ql in qlogs]
        fb_ids = [fb.id for fb in fbs]

    # Now delete the farmer
    async with adv_session_factory() as session:
        f_to_del = (await session.execute(select(Farmer).where(Farmer.id == farmer_id))).scalar_one()
        await session.delete(f_to_del)
        await session.commit()

    # Verify ALL related child records are purged
    async with adv_session_factory() as session:
        assert (await session.execute(select(Farmer).where(Farmer.id == farmer_id))).scalar_one_or_none() is None

        remaining_convs = (await session.execute(select(Conversation).where(Conversation.id.in_(conv_ids)))).scalars().all()
        assert len(remaining_convs) == 0, f"Conversations remained: {remaining_convs}"

        remaining_msgs = (await session.execute(select(Message).where(Message.id.in_(msg_ids)))).scalars().all()
        assert len(remaining_msgs) == 0, f"Messages remained: {remaining_msgs}"

        remaining_qlogs = (await session.execute(select(QueryLog).where(QueryLog.id.in_(qlog_ids)))).scalars().all()
        assert len(remaining_qlogs) == 0, f"QueryLogs remained: {remaining_qlogs}"

        remaining_fbs = (await session.execute(select(Feedback).where(Feedback.id.in_(fb_ids)))).scalars().all()
        assert len(remaining_fbs) == 0, f"Feedback remained: {remaining_fbs}"


@pytest.mark.asyncio
async def test_adversarial_cascade_delete_message_purges_log_and_feedback(
    adv_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Deleting a Message must cascade to its QueryLog and Feedback, without touching parent conversation."""
    async with adv_session_factory() as session:
        conv = Conversation(session_id="sess-msg-cascade")
        session.add(conv)
        await session.flush()

        msg = Message(conversation_id=conv.id, role="assistant", content_text="असिस्टेंट उत्तर")
        session.add(msg)
        await session.flush()

        ql = QueryLog(message_id=msg.id, total_latency_ms=400)
        fb = Feedback(message_id=msg.id, rating=4)
        session.add_all([ql, fb])
        await session.commit()

        conv_id = conv.id
        msg_id = msg.id
        ql_id = ql.id
        fb_id = fb.id

    # Delete message
    async with adv_session_factory() as session:
        m_del = (await session.execute(select(Message).where(Message.id == msg_id))).scalar_one()
        await session.delete(m_del)
        await session.commit()

    # Verify message, log, feedback are gone, but conversation remains
    async with adv_session_factory() as session:
        assert (await session.execute(select(Conversation).where(Conversation.id == conv_id))).scalar_one_or_none() is not None
        assert (await session.execute(select(Message).where(Message.id == msg_id))).scalar_one_or_none() is None
        assert (await session.execute(select(QueryLog).where(QueryLog.id == ql_id))).scalar_one_or_none() is None
        assert (await session.execute(select(Feedback).where(Feedback.id == fb_id))).scalar_one_or_none() is None


# ==============================================================================
# 4. Edge Cases: Payloads, Bounds, JSON Serialization
# ==============================================================================

@pytest.mark.asyncio
async def test_adversarial_long_payload_fidelity(
    adv_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Message content_text must support extremely long text payloads (20,000+ chars) with exact fidelity."""
    # 25,000 character Hindi and agricultural text payload
    chunk = "किसान साथी एआई कृषि सलाहकार प्रणाली गेहूं में पीला रतुआ का निवारण। "
    repeat_count = (25000 // len(chunk)) + 10
    huge_content = (chunk * repeat_count)[:25000]

    assert len(huge_content) == 25000

    async with adv_session_factory() as session:
        conv = Conversation(session_id="long-payload-session")
        session.add(conv)
        await session.flush()

        msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content_text=huge_content,
        )
        session.add(msg)
        await session.commit()
        msg_id = msg.id

    # Retrieve and verify byte/char fidelity
    async with adv_session_factory() as session:
        retrieved = (await session.execute(select(Message).where(Message.id == msg_id))).scalar_one()
        assert len(retrieved.content_text) == 25000
        assert retrieved.content_text == huge_content


@pytest.mark.asyncio
async def test_adversarial_json_malformed_and_edge_structures(
    adv_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Stress test JSON column in cited_sources: complex nested data, empty structures, and non-serializable objects."""
    async with adv_session_factory() as session:
        conv = Conversation(session_id="json-test-sess")
        session.add(conv)
        await session.flush()

        # 1. 500 items cited sources array
        large_sources = [
            {"index": i, "authority": f"ICAR_{i}", "url": f"https://icar.org.in/doc_{i}", "tags": ["wheat", "rust"]}
            for i in range(500)
        ]
        msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content_text="५०० स्रोतों के साथ उत्तर।",
            cited_sources=large_sources,
        )
        session.add(msg)
        await session.commit()
        msg_id = msg.id

    async with adv_session_factory() as session:
        retrieved = (await session.execute(select(Message).where(Message.id == msg_id))).scalar_one()
        assert len(retrieved.cited_sources) == 500
        assert retrieved.cited_sources[499]["authority"] == "ICAR_499"

    # 2. Non-serializable python object should fail serialization
    class UnserializableObject:
        pass

    async with adv_session_factory() as session:
        bad_msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content_text="अवैध स्रोत",
            cited_sources=[{"obj": UnserializableObject()}],  # cannot be JSON serialized
        )
        session.add(bad_msg)
        with pytest.raises((StatementError, TypeError)):
            await session.commit()


@pytest.mark.asyncio
async def test_adversarial_json_none_serializes_to_json_null_finding(
    adv_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Empirical finding: None on JSON columns serializes to JSON literal 'null', bypassing SQL NOT NULL.

    Because SQLAlchemy JSON uses none_as_null=False by default, passing None does NOT trigger
    an IntegrityError despite nullable=False; it persists as JSON 'null' and deserializes as None.
    """
    async with adv_session_factory() as session:
        conv = Conversation(session_id="json-null-sess")
        session.add(conv)
        await session.flush()

        msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content_text="निल स्रोत",
            cited_sources=None,  # type: ignore[arg-type]
        )
        session.add(msg)
        await session.commit()
        msg_id = msg.id

    async with adv_session_factory() as session:
        retrieved = (await session.execute(select(Message).where(Message.id == msg_id))).scalar_one()
        # Empirically proves that cited_sources is stored as JSON null and loaded as Python None
        assert retrieved.cited_sources is None


@pytest.mark.asyncio
async def test_adversarial_negative_latency_and_unbounded_rating_finding(
    adv_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Empirical investigation: Verify database accepts negative latencies and ratings > 5 due to lack of CheckConstraint.

    Documents a schema boundary finding: models define Integer columns without CheckConstraints,
    meaning domain validation relies entirely on application/Pydantic schemas rather than DB-level checks.
    """
    async with adv_session_factory() as session:
        conv = Conversation(session_id="bounds-test-sess")
        session.add(conv)
        await session.flush()

        msg = Message(conversation_id=conv.id, role="assistant", content_text="परीक्षण उत्तर")
        session.add(msg)
        await session.flush()

        # Insert negative latency and out of range rating
        qlog = QueryLog(
            message_id=msg.id,
            stt_latency_ms=-50,
            rag_latency_ms=-10,
            total_latency_ms=-60,
        )
        fb = Feedback(
            message_id=msg.id,
            rating=999,  # Documented as 1 to 5 stars, but unconstrained at DB level
        )
        session.add_all([qlog, fb])
        await session.commit()

        # Query back and empirically verify persistence of unbounded values
        retrieved_qlog = (await session.execute(select(QueryLog).where(QueryLog.message_id == msg.id))).scalar_one()
        assert retrieved_qlog.total_latency_ms == -60

        retrieved_fb = (await session.execute(select(Feedback).where(Feedback.message_id == msg.id))).scalar_one()
        assert retrieved_fb.rating == 999
