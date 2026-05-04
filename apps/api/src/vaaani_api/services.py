from __future__ import annotations

import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, desc, or_, select
from sqlalchemy.orm import Session

from vaaani_api.config import get_settings
from vaaani_api.db import SessionLocal
from vaaani_api.models import (
    AuditEvent,
    Capsule,
    CapsuleChunk,
    Commitment,
    Entity,
    Fact,
    GraphEdge,
    PackDraft,
    ReviewItem,
    Space,
    Thread,
)
from vaaani_api.providers.cognee import CogneeClient
from vaaani_api.providers.llm import OpenRouterLLM
from vaaani_api.providers.qdrant import QdrantRetriever
from vaaani_api.schemas import CapsuleCreate


DEFAULT_SPACE_NAME = "Work"
DEFAULT_INBOX_NAME = "Inbox"


def ensure_defaults(db: Session) -> tuple[Space, Thread]:
    space = db.scalar(select(Space).where(Space.name == DEFAULT_SPACE_NAME))
    if not space:
        space = Space(
            id="space_work",
            name=DEFAULT_SPACE_NAME,
            description="Default work memory boundary",
            privacy_policy={"retention": "default", "default_pack_eligible": True},
        )
        db.add(space)
        db.flush()

    inbox = db.scalar(select(Thread).where(and_(Thread.space_id == space.id, Thread.name == DEFAULT_INBOX_NAME)))
    if not inbox:
        inbox = Thread(
            id="thread_work_inbox",
            space_id=space.id,
            type="inbox",
            name=DEFAULT_INBOX_NAME,
            description="Fast capture landing zone",
            metadata_={"system": True},
        )
        db.add(inbox)
        db.flush()

    db.commit()
    return space, inbox


def create_capsule(db: Session, payload: CapsuleCreate) -> Capsule:
    default_space, default_inbox = ensure_defaults(db)
    space_id = payload.space_id or default_space.id
    home_thread_id = payload.home_thread_id or default_inbox.id
    title = payload.title or infer_title(payload.text)

    capsule = Capsule(
        space_id=space_id,
        home_thread_id=home_thread_id,
        title=title,
        source_type=payload.source_type,
        source_app=payload.source_app,
        raw_text=payload.text,
        normalized_text=None,
        participants=payload.participants,
        linked_thread_ids=payload.linked_thread_ids,
        metadata_=build_capsule_metadata(payload, space_id, home_thread_id),
        privacy_level=payload.privacy_level,
        allow_in_vaaani=payload.allow_in_vaaani,
        pack_eligible=payload.pack_eligible,
        realtime_eligible=payload.realtime_eligible,
        processing_status="pending",
        routing_status="inbox" if home_thread_id == default_inbox.id else "confirmed",
    )
    db.add(capsule)
    db.flush()
    db.add(
        AuditEvent(
            event_type="capsule.created",
            target_type="capsule",
            target_id=capsule.id,
            metadata_={"source_type": capsule.source_type, "space_id": capsule.space_id, "home_thread_id": capsule.home_thread_id},
        )
    )
    db.commit()
    db.refresh(capsule)
    return capsule


def build_capsule_metadata(payload: CapsuleCreate, space_id: str, home_thread_id: str) -> dict[str, Any]:
    metadata = dict(payload.metadata)
    metadata.update(
        {
            "space_id": space_id,
            "home_thread_id": home_thread_id,
            "linked_thread_ids": payload.linked_thread_ids,
            "source_type": payload.source_type,
            "source_app": payload.source_app,
            "allow_in_vaaani": payload.allow_in_vaaani,
            "pack_eligible": payload.pack_eligible,
            "realtime_eligible": payload.realtime_eligible,
            "approval_state": "not_required",
            "routing_status": "inbox",
            "processing_status": "pending",
        }
    )
    return metadata


def infer_title(text: str) -> str:
    first = next((line.strip() for line in text.splitlines() if line.strip()), "Untitled memory")
    return first[:80]


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def chunk_text(text: str, max_chars: int = 1400) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs or [text]:
        if len(current) + len(paragraph) + 2 <= max_chars:
            current = f"{current}\n\n{paragraph}".strip()
        else:
            if current:
                chunks.append(current)
            if len(paragraph) <= max_chars:
                current = paragraph
            else:
                chunks.extend(paragraph[i : i + max_chars] for i in range(0, len(paragraph), max_chars))
                current = ""
    if current:
        chunks.append(current)
    return chunks[:200]


async def process_capsule(capsule_id: str) -> None:
    settings = get_settings()
    retriever = QdrantRetriever(settings)
    cognee = CogneeClient(settings)
    llm = OpenRouterLLM(settings)

    with SessionLocal() as db:
        capsule = db.get(Capsule, capsule_id)
        if not capsule:
            return
        try:
            text = normalize_text(capsule.raw_text or "")
            capsule.normalized_text = text
            capsule.processing_status = "normalizing"
            capsule.metadata_ = {**capsule.metadata_, "normalized_at": datetime.now(UTC).isoformat()}
            db.commit()

            chunk_texts = chunk_text(text)
            chunk_records: list[CapsuleChunk] = []
            for index, chunk in enumerate(chunk_texts):
                chunk_record = CapsuleChunk(
                    capsule_id=capsule.id,
                    chunk_index=index,
                    text=chunk,
                    source_span={"kind": "char_chunk", "index": index},
                    metadata_={"chunk_strategy": "paragraph_then_char", "max_chars": 1400},
                )
                chunk_records.append(chunk_record)
                db.add(chunk_record)
            capsule.processing_status = "indexed_local"
            db.commit()

            retriever_result = await retriever.index_chunks(
                capsule=capsule,
                chunks=[{"id": chunk.id, "text": chunk.text, "chunk_index": chunk.chunk_index} for chunk in chunk_records],
            )
            capsule.metadata_ = {**capsule.metadata_, "retriever": retriever_result}
            db.commit()

            extraction = await llm.extract_memory(text)
            capsule.metadata_ = {**capsule.metadata_, "extraction": {"provider": "openrouter" if llm.configured else "heuristic"}}
            apply_extraction(db, capsule, extraction)

            graph_text = graph_memory_text(capsule, extraction)
            cognee_result = await cognee.remember(graph_text, metadata={"capsule_id": capsule.id, "space_id": capsule.space_id})
            capsule.metadata_ = {**capsule.metadata_, "cognee": cognee_result}
            capsule.processing_status = "processed"
            db.add(
                AuditEvent(
                    event_type="capsule.processed",
                    target_type="capsule",
                    target_id=capsule.id,
                    metadata_={"retriever": retriever_result.get("status"), "cognee": cognee_result.get("status")},
                )
            )
            db.commit()
        except Exception as exc:  # noqa: BLE001 - preserve failure details in memory pipeline
            capsule.processing_status = "failed"
            capsule.metadata_ = {**capsule.metadata_, "processing_error": str(exc)}
            db.add(
                AuditEvent(
                    event_type="capsule.processing_failed",
                    target_type="capsule",
                    target_id=capsule.id,
                    metadata_={"error": str(exc)},
                )
            )
            db.commit()


def apply_extraction(db: Session, capsule: Capsule, extraction: dict[str, Any]) -> None:
    entities_by_name: dict[str, Entity] = {}
    for item in extraction.get("entities", []) or []:
        name = (item.get("name") or "").strip()
        if not name:
            continue
        entity = get_or_create_entity(db, capsule, item.get("type") or "topic", name, int(item.get("confidence") or 50))
        entities_by_name[name.lower()] = entity
        db.add(
            GraphEdge(
                space_id=capsule.space_id,
                from_id=capsule.id,
                to_id=entity.id,
                edge_type="mentions",
                strength=55,
                confidence=int(item.get("confidence") or 50),
                source_capsule_id=capsule.id,
                metadata_={"name": name},
            )
        )

    capsule.entity_mentions = [{"name": entity.display_name, "entity_id": entity.id, "type": entity.type} for entity in entities_by_name.values()]

    first_chunk = db.scalar(select(CapsuleChunk).where(CapsuleChunk.capsule_id == capsule.id).order_by(CapsuleChunk.chunk_index))

    for item in extraction.get("facts", []) or []:
        impact = item.get("impact_level") or "medium"
        fact = Fact(
            space_id=capsule.space_id,
            subject_entity_id=entity_id_for_subject(entities_by_name, item.get("subject")),
            predicate=item.get("predicate") or "noted",
            object_value=item.get("object_value") or "",
            fact_type=item.get("fact_type") or "status",
            confidence=int(item.get("confidence") or 50),
            impact_level=impact,
            certainty="inferred",
            current_status="draft" if impact in {"medium", "high"} else "current",
            source_capsule_id=capsule.id,
            source_chunk_id=first_chunk.id if first_chunk else None,
        )
        db.add(fact)
        db.flush()
        db.add(
            GraphEdge(
                space_id=capsule.space_id,
                from_id=capsule.id,
                to_id=fact.id,
                edge_type="supports_fact",
                strength=70,
                confidence=fact.confidence,
                source_capsule_id=capsule.id,
            )
        )
        if impact in {"medium", "high"}:
            db.add(
                ReviewItem(
                    space_id=capsule.space_id,
                    capsule_id=capsule.id,
                    item_type="fact",
                    title=f"Review fact: {fact.predicate}",
                    body=fact.object_value,
                    impact_level=impact,
                    payload={"fact_id": fact.id},
                )
            )

    for item in extraction.get("commitments", []) or []:
        impact = item.get("impact_level") or "medium"
        commitment = Commitment(
            space_id=capsule.space_id,
            owner_entity_id=entity_id_for_subject(entities_by_name, item.get("owner")),
            beneficiary_entity_id=entity_id_for_subject(entities_by_name, item.get("beneficiary")),
            description=item.get("description") or "",
            confidence=int(item.get("confidence") or 50),
            review_status="draft" if impact in {"medium", "high"} else "approved",
            source_capsule_id=capsule.id,
            source_chunk_id=first_chunk.id if first_chunk else None,
        )
        db.add(commitment)
        db.flush()
        db.add(
            GraphEdge(
                space_id=capsule.space_id,
                from_id=capsule.id,
                to_id=commitment.id,
                edge_type="contains_commitment",
                strength=70,
                confidence=commitment.confidence,
                source_capsule_id=capsule.id,
            )
        )
        if impact in {"medium", "high"}:
            db.add(
                ReviewItem(
                    space_id=capsule.space_id,
                    capsule_id=capsule.id,
                    item_type="commitment",
                    title="Review commitment",
                    body=commitment.description,
                    impact_level=impact,
                    payload={"commitment_id": commitment.id},
                )
            )

    for item in extraction.get("decisions", []) or []:
        db.add(
            ReviewItem(
                space_id=capsule.space_id,
                capsule_id=capsule.id,
                item_type="decision",
                title="Review decision",
                body=item.get("description") or "",
                impact_level=item.get("impact_level") or "medium",
                payload=item,
            )
        )
    db.commit()


def get_or_create_entity(db: Session, capsule: Capsule, entity_type: str, name: str, confidence: int) -> Entity:
    entity = db.scalar(
        select(Entity).where(
            and_(
                Entity.space_id == capsule.space_id,
                Entity.type == entity_type,
                or_(Entity.display_name == name, Entity.canonical_name == name.lower()),
            )
        )
    )
    if entity:
        entity.last_seen_at = datetime.now(UTC)
        return entity

    entity = Entity(
        space_id=capsule.space_id,
        type=entity_type,
        display_name=name,
        canonical_name=name.lower(),
        confidence=confidence,
        created_from_capsule_id=capsule.id,
        last_seen_at=datetime.now(UTC),
    )
    db.add(entity)
    db.flush()

    if entity_type in {"person", "project", "org", "topic"}:
        thread = Thread(
            space_id=capsule.space_id,
            type=entity_type,
            name=name,
            metadata_={"entity_id": entity.id, "auto_created": True},
        )
        db.add(thread)
        db.flush()
        db.add(
            GraphEdge(
                space_id=capsule.space_id,
                from_id=entity.id,
                to_id=thread.id,
                edge_type="home_thread",
                strength=90,
                confidence=confidence,
                source_capsule_id=capsule.id,
            )
        )
    return entity


def entity_id_for_subject(entities_by_name: dict[str, Entity], value: Any) -> str | None:
    if not value:
        return None
    entity = entities_by_name.get(str(value).lower())
    return entity.id if entity else None


def graph_memory_text(capsule: Capsule, extraction: dict[str, Any]) -> str:
    return "\n".join(
        [
            f"Capsule {capsule.id}: {capsule.title}",
            f"Space: {capsule.space_id}",
            f"Home thread: {capsule.home_thread_id}",
            f"Participants: {', '.join(capsule.participants or [])}",
            f"Source: {capsule.source_type}",
            "Extracted memory:",
            str(extraction),
            "Source text:",
            (capsule.normalized_text or "")[:4000],
        ]
    )


def local_retrieve(db: Session, query: str, space_id: str | None = None, thread_id: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
    terms = [term.lower() for term in re.findall(r"[a-zA-Z0-9$]+", query) if len(term) > 2]
    term_counts = Counter(terms)

    stmt = select(CapsuleChunk, Capsule).join(Capsule, CapsuleChunk.capsule_id == Capsule.id)
    if space_id:
        stmt = stmt.where(Capsule.space_id == space_id)
    if thread_id:
        stmt = stmt.where(Capsule.home_thread_id == thread_id)
    stmt = stmt.order_by(desc(Capsule.captured_at)).limit(200)

    scored: list[dict[str, Any]] = []
    for chunk, capsule in db.execute(stmt).all():
        text_lower = chunk.text.lower()
        score = sum(text_lower.count(term) * weight for term, weight in term_counts.items())
        if score == 0 and terms:
            continue
        freshness = 1.0 / max(1, (datetime.now(UTC).replace(tzinfo=None) - capsule.captured_at.replace(tzinfo=None)).days + 1)
        scored.append(
            {
                "capsule_id": capsule.id,
                "chunk_id": chunk.id,
                "title": capsule.title,
                "excerpt": chunk.text[:500],
                "score": float(score) + freshness,
            }
        )
    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:limit]


async def answer_question(db: Session, query: str, space_id: str | None, thread_id: str | None) -> dict[str, Any]:
    settings = get_settings()
    retriever = QdrantRetriever(settings)
    cognee = CogneeClient(settings)
    llm = OpenRouterLLM(settings)

    local_sources = local_retrieve(db, query, space_id=space_id, thread_id=thread_id)
    qdrant_status = await retriever.search(
        query,
        filters={
            "space_id": space_id,
            "home_thread_id": thread_id,
            "allow_in_vaaani": True,
        },
    )
    cognee_status = await cognee.recall(query)
    graph_context = summarize_graph_context(cognee_status)
    sources = merge_sources(qdrant_status.get("results", []), local_sources)

    facts = db.scalars(select(Fact).where(Fact.current_status == "current").limit(12)).all()
    commitments = db.scalars(select(Commitment).where(Commitment.status == "open").limit(12)).all()
    context = {
        "approved_facts": [f"{fact.predicate}: {fact.object_value}" for fact in facts],
        "open_commitments": [commitment.description for commitment in commitments],
        "sources": sources,
        "graph_context": graph_context,
    }

    if llm.configured:
        answer = await llm.chat(
            [
                {
                    "role": "system",
                    "content": (
                        "You answer from Vaaani Brain context only. If evidence is missing, say what is missing. "
                        "Prefer current approved facts over historical evidence. Include concise source references."
                    ),
                },
                {"role": "user", "content": f"Question: {query}\nContext: {context}"},
            ],
            temperature=0.1,
        )
    else:
        if sources:
            answer = "I found related Brain context, but OpenRouter is not configured yet. The strongest source is: " + sources[0]["excerpt"]
        else:
            answer = "I do not have enough indexed Brain context for that yet."

    return {
        "answer": answer,
        "sources": sources,
        "graph_context": graph_context,
        "retrieval_status": {"qdrant": qdrant_status.get("status"), "keyword": len(local_sources), "cognee": cognee_status.get("status")},
    }


def merge_sources(*source_lists: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for sources in source_lists:
        for source in sources:
            key = source.get("chunk_id") or source.get("capsule_id")
            if not key:
                continue
            existing = merged.get(key)
            if not existing or float(source.get("score", 0)) > float(existing.get("score", 0)):
                merged[key] = source
    return sorted(merged.values(), key=lambda item: float(item.get("score", 0)), reverse=True)[:8]


def summarize_graph_context(cognee_status: dict[str, Any]) -> list[str]:
    results = cognee_status.get("results")
    if not results:
        return []
    if isinstance(results, list):
        return [str(item)[:300] for item in results[:8]]
    return [str(results)[:600]]


def approve_review_item(db: Session, review_item: ReviewItem, status: str) -> ReviewItem:
    review_item.status = status
    payload = review_item.payload or {}
    if status == "approved":
        if fact_id := payload.get("fact_id"):
            fact = db.get(Fact, fact_id)
            if fact:
                fact.current_status = "current"
        if commitment_id := payload.get("commitment_id"):
            commitment = db.get(Commitment, commitment_id)
            if commitment:
                commitment.review_status = "approved"
    db.add(
        AuditEvent(
            event_type=f"review.{status}",
            target_type="review_item",
            target_id=review_item.id,
            metadata_={"payload": payload},
        )
    )
    db.commit()
    db.refresh(review_item)
    return review_item


def prepare_pack_draft(db: Session, title: str, space_id: str, participant_names: list[str], thread_ids: list[str]) -> PackDraft:
    eligible_capsules = db.scalars(
        select(Capsule)
        .where(
            and_(
                Capsule.space_id == space_id,
                Capsule.pack_eligible.is_(True),
                Capsule.allow_in_vaaani.is_(True),
                Capsule.privacy_level != "restricted",
            )
        )
        .order_by(desc(Capsule.captured_at))
        .limit(20)
    ).all()
    facts = db.scalars(select(Fact).where(and_(Fact.space_id == space_id, Fact.current_status == "current")).limit(20)).all()
    commitments = db.scalars(select(Commitment).where(and_(Commitment.space_id == space_id, Commitment.status == "open")).limit(20)).all()
    pack = PackDraft(
        space_id=space_id,
        title=title,
        scope={"participant_names": participant_names, "thread_ids": thread_ids},
        policy={"source": "manual_prepare", "allow_realtime": True},
        selected_capsule_ids=[capsule.id for capsule in eligible_capsules],
        selected_fact_ids=[fact.id for fact in facts],
        selected_commitment_ids=[commitment.id for commitment in commitments],
        graph_summary={"status": "pending_cognee_graph_preview"},
        expires_at=datetime.now(UTC) + timedelta(hours=3),
    )
    db.add(pack)
    db.commit()
    db.refresh(pack)
    return pack
