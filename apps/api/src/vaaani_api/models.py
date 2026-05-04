import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from vaaani_api.db import Base


def now_utc() -> datetime:
    return datetime.now(UTC)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


class Space(Base):
    __tablename__ = "spaces"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("space"))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    privacy_policy: Mapped[dict] = mapped_column(JSON, default=dict)
    default_realtime_eligible: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)

    threads: Mapped[list["Thread"]] = relationship(back_populates="space")


class Thread(Base):
    __tablename__ = "threads"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("thread"))
    space_id: Mapped[str] = mapped_column(ForeignKey("spaces.id"), index=True)
    type: Mapped[str] = mapped_column(String(32), default="custom")
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)

    space: Mapped[Space] = relationship(back_populates="threads")
    home_capsules: Mapped[list["Capsule"]] = relationship(back_populates="home_thread")


class Capsule(Base):
    __tablename__ = "capsules"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("cap"))
    space_id: Mapped[str] = mapped_column(ForeignKey("spaces.id"), index=True)
    home_thread_id: Mapped[str] = mapped_column(ForeignKey("threads.id"), index=True)
    title: Mapped[str] = mapped_column(String(260), default="Untitled memory")
    source_type: Mapped[str] = mapped_column(String(40), default="text_note")
    source_app: Mapped[str | None] = mapped_column(String(120))
    raw_text: Mapped[str | None] = mapped_column(Text)
    normalized_text: Mapped[str | None] = mapped_column(Text)
    raw_payload_path: Mapped[str | None] = mapped_column(Text)
    participants: Mapped[list] = mapped_column(JSON, default=list)
    linked_thread_ids: Mapped[list] = mapped_column(JSON, default=list)
    entity_mentions: Mapped[list] = mapped_column(JSON, default=list)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    privacy_level: Mapped[str] = mapped_column(String(32), default="normal")
    pii_status: Mapped[str] = mapped_column(String(32), default="unknown")
    redaction_status: Mapped[str] = mapped_column(String(32), default="not_required")
    allow_in_vaaani: Mapped[bool] = mapped_column(Boolean, default=True)
    pack_eligible: Mapped[bool] = mapped_column(Boolean, default=True)
    realtime_eligible: Mapped[bool] = mapped_column(Boolean, default=True)
    routing_status: Mapped[str] = mapped_column(String(32), default="inbox")
    processing_status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    approval_state: Mapped[str] = mapped_column(String(32), default="not_required")
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, index=True)
    occurred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)

    home_thread: Mapped[Thread] = relationship(back_populates="home_capsules")
    chunks: Mapped[list["CapsuleChunk"]] = relationship(back_populates="capsule", cascade="all, delete-orphan")


class CapsuleChunk(Base):
    __tablename__ = "capsule_chunks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("chunk"))
    capsule_id: Mapped[str] = mapped_column(ForeignKey("capsules.id"), index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    text: Mapped[str] = mapped_column(Text)
    source_span: Mapped[dict] = mapped_column(JSON, default=dict)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    retriever_document_id: Mapped[str | None] = mapped_column(String(200))
    embedding_model: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    capsule: Mapped[Capsule] = relationship(back_populates="chunks")


class Entity(Base):
    __tablename__ = "entities"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("entity"))
    space_id: Mapped[str] = mapped_column(ForeignKey("spaces.id"), index=True)
    type: Mapped[str] = mapped_column(String(32), default="topic")
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    canonical_name: Mapped[str | None] = mapped_column(String(200))
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    external_refs: Mapped[dict] = mapped_column(JSON, default=dict)
    confidence: Mapped[int] = mapped_column(Integer, default=70)
    bridged_entity_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_from_capsule_id: Mapped[str | None] = mapped_column(String(64))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class Fact(Base):
    __tablename__ = "facts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("fact"))
    space_id: Mapped[str] = mapped_column(ForeignKey("spaces.id"), index=True)
    subject_entity_id: Mapped[str | None] = mapped_column(String(64), index=True)
    predicate: Mapped[str] = mapped_column(String(120), nullable=False)
    object_value: Mapped[str] = mapped_column(Text, nullable=False)
    fact_type: Mapped[str] = mapped_column(String(40), default="status")
    certainty: Mapped[str] = mapped_column(String(32), default="inferred")
    confidence: Mapped[int] = mapped_column(Integer, default=60)
    impact_level: Mapped[str] = mapped_column(String(32), default="low")
    current_status: Mapped[str] = mapped_column(String(32), default="draft")
    source_capsule_id: Mapped[str | None] = mapped_column(String(64), index=True)
    source_chunk_id: Mapped[str | None] = mapped_column(String(64))
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    supersedes_fact_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class Commitment(Base):
    __tablename__ = "commitments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("commit"))
    space_id: Mapped[str] = mapped_column(ForeignKey("spaces.id"), index=True)
    owner_entity_id: Mapped[str | None] = mapped_column(String(64), index=True)
    beneficiary_entity_id: Mapped[str | None] = mapped_column(String(64), index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), default="open")
    priority: Mapped[str] = mapped_column(String(32), default="normal")
    confidence: Mapped[int] = mapped_column(Integer, default=60)
    review_status: Mapped[str] = mapped_column(String(32), default="draft")
    source_capsule_id: Mapped[str | None] = mapped_column(String(64), index=True)
    source_chunk_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class GraphEdge(Base):
    __tablename__ = "graph_edges"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("edge"))
    space_id: Mapped[str] = mapped_column(ForeignKey("spaces.id"), index=True)
    from_id: Mapped[str] = mapped_column(String(64), index=True)
    to_id: Mapped[str] = mapped_column(String(64), index=True)
    edge_type: Mapped[str] = mapped_column(String(60), index=True)
    strength: Mapped[int] = mapped_column(Integer, default=50)
    confidence: Mapped[int] = mapped_column(Integer, default=60)
    source_capsule_id: Mapped[str | None] = mapped_column(String(64), index=True)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    visible_in_graph: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class ReviewItem(Base):
    __tablename__ = "review_items"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("review"))
    space_id: Mapped[str] = mapped_column(ForeignKey("spaces.id"), index=True)
    capsule_id: Mapped[str | None] = mapped_column(String(64), index=True)
    item_type: Mapped[str] = mapped_column(String(40), default="fact")
    title: Mapped[str] = mapped_column(String(260), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    impact_level: Mapped[str] = mapped_column(String(32), default="medium")
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("audit"))
    actor_id: Mapped[str | None] = mapped_column(String(64))
    event_type: Mapped[str] = mapped_column(String(80), index=True)
    target_type: Mapped[str] = mapped_column(String(40))
    target_id: Mapped[str] = mapped_column(String(64), index=True)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class PackDraft(Base):
    __tablename__ = "pack_drafts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("pack"))
    space_id: Mapped[str] = mapped_column(ForeignKey("spaces.id"), index=True)
    title: Mapped[str] = mapped_column(String(260), nullable=False)
    scope: Mapped[dict] = mapped_column(JSON, default=dict)
    policy: Mapped[dict] = mapped_column(JSON, default=dict)
    selected_capsule_ids: Mapped[list] = mapped_column(JSON, default=list)
    selected_fact_ids: Mapped[list] = mapped_column(JSON, default=list)
    selected_commitment_ids: Mapped[list] = mapped_column(JSON, default=list)
    graph_summary: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[int] = mapped_column(Integer, default=1)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
