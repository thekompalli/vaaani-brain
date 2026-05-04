from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SpaceOut(BaseModel):
    id: str
    name: str
    description: str | None = None
    default_realtime_eligible: bool


class ThreadCreate(BaseModel):
    space_id: str
    type: str = "custom"
    name: str
    description: str | None = None
    aliases: list[str] = Field(default_factory=list)


class ThreadOut(BaseModel):
    id: str
    space_id: str
    type: str
    name: str
    description: str | None = None
    archived: bool


class CapsuleCreate(BaseModel):
    text: str
    title: str | None = None
    source_type: str = "text_note"
    source_app: str | None = None
    space_id: str | None = None
    home_thread_id: str | None = None
    linked_thread_ids: list[str] = Field(default_factory=list)
    participants: list[str] = Field(default_factory=list)
    privacy_level: str = "normal"
    allow_in_vaaani: bool = True
    pack_eligible: bool = True
    realtime_eligible: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class CapsuleOut(BaseModel):
    id: str
    space_id: str
    home_thread_id: str
    title: str
    source_type: str
    source_app: str | None = None
    raw_text: str | None = None
    normalized_text: str | None = None
    participants: list[Any]
    linked_thread_ids: list[Any]
    entity_mentions: list[Any]
    metadata: dict[str, Any]
    privacy_level: str
    allow_in_vaaani: bool
    pack_eligible: bool
    realtime_eligible: bool
    routing_status: str
    processing_status: str
    approval_state: str
    captured_at: datetime


class ReviewItemOut(BaseModel):
    id: str
    space_id: str
    capsule_id: str | None = None
    item_type: str
    title: str
    body: str
    payload: dict[str, Any]
    impact_level: str
    status: str
    created_at: datetime


class ReviewDecision(BaseModel):
    status: str = Field(pattern="^(approved|rejected|kept_as_note)$")


class FactOut(BaseModel):
    id: str
    space_id: str
    subject_entity_id: str | None = None
    predicate: str
    object_value: str
    fact_type: str
    certainty: str
    confidence: int
    impact_level: str
    current_status: str
    source_capsule_id: str | None = None


class CommitmentOut(BaseModel):
    id: str
    space_id: str
    owner_entity_id: str | None = None
    beneficiary_entity_id: str | None = None
    description: str
    status: str
    priority: str
    confidence: int
    review_status: str
    source_capsule_id: str | None = None


class AskRequest(BaseModel):
    query: str
    space_id: str | None = None
    thread_id: str | None = None
    pack_id: str | None = None


class AskSource(BaseModel):
    capsule_id: str
    chunk_id: str | None = None
    title: str
    excerpt: str
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: list[AskSource]
    graph_context: list[str] = Field(default_factory=list)
    retrieval_status: dict[str, Any] = Field(default_factory=dict)


class GraphNode(BaseModel):
    id: str
    label: str
    type: str


class GraphEdgeOut(BaseModel):
    id: str
    from_id: str
    to_id: str
    edge_type: str
    strength: int
    confidence: int


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdgeOut]


class PackPrepareRequest(BaseModel):
    title: str
    space_id: str
    participant_names: list[str] = Field(default_factory=list)
    thread_ids: list[str] = Field(default_factory=list)

