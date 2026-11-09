"""SQLAlchemy 2.0 declarative database models for KisanSaathi-AI.

Supports both PostgreSQL (production) and SQLite (tests and local dev).
Adheres strictly to modern SQLAlchemy 2.0 typing (Mapped, mapped_column).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy declarative models."""

    pass


class Farmer(Base):
    """Registered farmer profile."""

    __tablename__ = "farmers"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
        doc="Unique identifier for the farmer",
    )
    phone_number: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        index=True,
        nullable=False,
        doc="E.164 or national phone number (e.g., +919876543210)",
    )
    name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Farmer full name",
    )
    district: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="District name (e.g., Varanasi, Ludhiana)",
    )
    state: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="State name (e.g., Uttar Pradesh, Punjab)",
    )
    preferred_language: Mapped[str] = mapped_column(
        String(10),
        default="hi-IN",
        nullable=False,
        doc="BCP-47 language code (default 'hi-IN')",
    )
    primary_crops: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
        doc="List of principal crops cultivated (e.g., ['wheat', 'mustard'])",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
        doc="UTC timestamp of profile creation",
    )

    # Relationships
    conversations: Mapped[List[Conversation]] = relationship(
        "Conversation",
        back_populates="farmer",
        cascade="all, delete-orphan",
        order_by="Conversation.started_at.desc()",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Farmer(id={self.id}, phone={self.phone_number}, name={self.name})>"


class Conversation(Base):
    """Interactive voice or text conversation session."""

    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    farmer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("farmers.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
        doc="Optional foreign key to farmer (nullable to allow anonymous sessions)",
    )
    session_id: Mapped[str] = mapped_column(
        String(100),
        index=True,
        nullable=False,
        doc="Browser or client session identifier",
    )
    title: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
        default="कृषि परामर्श सत्र",
        server_default="कृषि परामर्श सत्र",
        doc="Short title or summary of conversation session",
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    farmer: Mapped[Optional[Farmer]] = relationship(
        "Farmer",
        back_populates="conversations",
        lazy="selectin",
    )
    messages: Mapped[List[Message]] = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.timestamp.asc()",
        lazy="selectin",
    )
    feedbacks: Mapped[List[Feedback]] = relationship(
        "Feedback",
        back_populates="conversation",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, session={self.session_id}, farmer_id={self.farmer_id})>"


class Message(Base):
    """Individual dialogue turn (user query or assistant response)."""

    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="'user' or 'assistant'",
    )
    content_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        doc="Hindi or English transcript/text content",
    )
    audio_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        doc="URL or static filesystem path to synthesized/recorded WAV file",
    )
    audio_duration_seconds: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
        doc="Duration of the audio clip in seconds",
    )
    cited_sources: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
        doc="Grounded ICAR/CIBRC source citations [{'title': ..., 'authority': ..., 'year': ...}]",
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        index=True,
        nullable=False,
    )

    # Relationships
    conversation: Mapped[Conversation] = relationship(
        "Conversation",
        back_populates="messages",
        lazy="selectin",
    )
    query_log: Mapped[Optional[QueryLog]] = relationship(
        "QueryLog",
        back_populates="message",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    feedback: Mapped[Optional[Feedback]] = relationship(
        "Feedback",
        back_populates="message",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Message(id={self.id}, role={self.role}, timestamp={self.timestamp})>"


class QueryLog(Base):
    """Latency analytics, RAG attribution, and CIBRC safety inspection audit."""

    __tablename__ = "query_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("messages.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
        doc="Associated assistant message ID",
    )
    query_text: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="User query that prompted this execution",
    )
    stt_latency_ms: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Gnani STT turnaround latency in milliseconds",
    )
    rag_latency_ms: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="ChromaDB vector retrieval latency in milliseconds",
    )
    llm_latency_ms: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Reasoning engine turnaround latency in milliseconds",
    )
    tts_latency_ms: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Gnani TTS synthesis latency in milliseconds",
    )
    total_latency_ms: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="End-to-end voice loop turnaround latency in milliseconds",
    )
    safety_flag: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        doc="True if safety validator flagged potential risk or banned chemical",
    )
    blocked_substances: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
        doc="List of banned substances intercepted (e.g., ['Endosulfan', 'Monocrotophos'])",
    )
    escalated: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        doc="True if query triggered Kisan Call Centre (1800-180-1551) escalation",
    )

    # Relationships
    message: Mapped[Message] = relationship(
        "Message",
        back_populates="query_log",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<QueryLog(id={self.id}, message_id={self.message_id}, total_ms={self.total_latency_ms})>"


class Feedback(Base):
    """Farmer quality rating and response evaluation."""

    __tablename__ = "feedback"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    conversation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
        doc="Conversation session being rated",
    )
    message_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("messages.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
        doc="Optional assistant message being rated",
    )
    rating: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        doc="Farmer rating (1 to 5 stars)",
    )
    comments: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Optional feedback comments or audio transcription remarks",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )

    # Property synonym to seamlessly support singular comment and plural comments
    @property
    def comment(self) -> Optional[str]:
        return self.comments

    @comment.setter
    def comment(self, value: Optional[str]) -> None:
        self.comments = value

    # Relationships
    conversation: Mapped[Optional[Conversation]] = relationship(
        "Conversation",
        back_populates="feedbacks",
        lazy="selectin",
    )
    message: Mapped[Optional[Message]] = relationship(
        "Message",
        back_populates="feedback",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Feedback(id={self.id}, conversation_id={self.conversation_id}, message_id={self.message_id}, rating={self.rating})>"


class FarmProfile(Base):
    """Detailed farm profile for precision agriculture advisory."""

    __tablename__ = "farm_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    farmer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("farmers.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    district: Mapped[str] = mapped_column(
        String(100),
        default="Meerut",
        nullable=False,
        doc="District name (pilot focus: Western UP / Meerut)",
    )
    state: Mapped[str] = mapped_column(
        String(100),
        default="Uttar Pradesh",
        nullable=False,
    )
    agro_climatic_zone: Mapped[str] = mapped_column(
        String(100),
        default="Western Plain Zone (UP-3)",
        nullable=False,
    )
    farm_size_acres: Mapped[float] = mapped_column(
        Float,
        default=3.0,
        nullable=False,
        doc="Total cultivable land size in acres",
    )
    soil_type: Mapped[str] = mapped_column(
        String(50),
        default="Sandy Loam",
        nullable=False,
        doc="Soil classification (Alluvial, Sandy Loam, Clay Loam, Loam)",
    )
    irrigation_source: Mapped[str] = mapped_column(
        String(50),
        default="Tubewell",
        nullable=False,
        doc="Irrigation infrastructure: Tubewell, Canal, Drip, Rainfed, Multiple",
    )
    primary_goal: Mapped[str] = mapped_column(
        String(50),
        default="max_profit",
        nullable=False,
        doc="Farmer objective: max_profit, highest_quality, max_yield, low_input",
    )
    budget_inr: Mapped[float] = mapped_column(
        Float,
        default=50000.0,
        nullable=False,
        doc="Available operating capital / budget in INR",
    )
    previous_crop: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        default="Paddy (धान)",
        doc="Preceding crop in field for rotational evaluation",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    soil_samples: Mapped[List[SoilSample]] = relationship(
        "SoilSample",
        back_populates="farm_profile",
        cascade="all, delete-orphan",
        order_by="SoilSample.created_at.desc()",
        lazy="selectin",
    )
    advisories: Mapped[List[CropAdvisoryRecord]] = relationship(
        "CropAdvisoryRecord",
        back_populates="farm_profile",
        cascade="all, delete-orphan",
        order_by="CropAdvisoryRecord.created_at.desc()",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<FarmProfile(id={self.id}, district={self.district}, acres={self.farm_size_acres})>"


class SoilSample(Base):
    """Laboratory or Soil Health Card measurements for a farm."""

    __tablename__ = "soil_samples"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    farm_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("farm_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    ph: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=7.2,
        doc="Soil pH measure (acidity / alkalinity)",
    )
    ec: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.45,
        doc="Electrical Conductivity in dS/m (salinity)",
    )
    organic_carbon: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.55,
        doc="Organic Carbon percentage (OC %)",
    )
    nitrogen_kg_ha: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=260.0,
        doc="Available Nitrogen in kg/ha",
    )
    phosphorus_kg_ha: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=18.5,
        doc="Available Phosphorus (P2O5) in kg/ha",
    )
    potassium_kg_ha: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=220.0,
        doc="Available Potassium (K2O) in kg/ha",
    )
    zinc_ppm: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        default=0.52,
        doc="Available Zinc (Zn) in parts per million (ppm)",
    )
    iron_ppm: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        default=5.8,
        doc="Available Iron (Fe) in ppm",
    )
    sulphur_ppm: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        default=8.5,
        doc="Available Sulphur (S) in ppm",
    )
    health_score: Mapped[int] = mapped_column(
        Integer,
        default=72,
        nullable=False,
        doc="Computed aggregate Soil Health Score (0 to 100)",
    )
    amendment_recommendations: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
        doc="Certified Soil Health Card corrective amendments",
    )
    source: Mapped[str] = mapped_column(
        String(50),
        default="manual_entry",
        nullable=False,
        doc="Source of data: manual_entry, soil_health_card, lab_report",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    farm_profile: Mapped[Optional[FarmProfile]] = relationship(
        "FarmProfile",
        back_populates="soil_samples",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<SoilSample(id={self.id}, pH={self.ph}, score={self.health_score})>"


class CropAdvisoryRecord(Base):
    """Archived crop recommendation and profitability analysis."""

    __tablename__ = "crop_advisories"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    farm_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("farm_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    season: Mapped[str] = mapped_column(
        String(20),
        default="Rabi",
        nullable=False,
        doc="Cropping season: Rabi, Kharif, Zaid",
    )
    recommended_crops: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
        doc="Ranked list of evaluated crops with scores and economic indicators",
    )
    selected_crop: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Selected crop by farmer (e.g. Wheat, Mustard)",
    )
    cultivation_plan: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Stage-by-stage 6-phase cultivation schedule",
    )
    profitability_breakdown: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Conservative, Expected, Optimistic economics",
    )
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    farm_profile: Mapped[Optional[FarmProfile]] = relationship(
        "FarmProfile",
        back_populates="advisories",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<CropAdvisoryRecord(id={self.id}, season={self.season}, selected={self.selected_crop})>"
