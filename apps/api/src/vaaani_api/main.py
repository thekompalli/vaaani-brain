from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from vaaani_api.config import get_settings
from vaaani_api.db import SessionLocal, get_db, init_db
from vaaani_api.models import (
    Capsule,
    Commitment,
    Entity,
    Fact,
    GraphEdge,
    ReviewItem,
    Space,
    Thread,
)
from vaaani_api.providers.cognee import CogneeClient
from vaaani_api.providers.llm import OpenRouterLLM
from vaaani_api.providers.qdrant import QdrantRetriever
from vaaani_api.schemas import (
    AskRequest,
    AskResponse,
    CapsuleCreate,
    CapsuleOut,
    FactOut,
    GraphEdgeOut,
    GraphNode,
    GraphResponse,
    PackPrepareRequest,
    ReviewDecision,
    ReviewItemOut,
    SpaceOut,
    ThreadCreate,
    ThreadOut,
)
from vaaani_api.services import (
    answer_question,
    approve_review_item,
    create_capsule,
    ensure_defaults,
    prepare_pack_draft,
    process_capsule,
)


settings = get_settings()
app = FastAPI(title="Vaaani Brain API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    init_db()
    with SessionLocal() as db:
        ensure_defaults(db)


@app.get("/health")
def health() -> dict[str, Any]:
    qdrant = QdrantRetriever(settings)
    return {
        "status": "ok",
        "retriever": settings.retriever_provider,
        "qdrant_configured": qdrant.configured,
        "qdrant": qdrant.status,
        "cognee_configured": CogneeClient(settings).configured,
        "openrouter_configured": OpenRouterLLM(settings).configured,
    }


@app.get("/spaces", response_model=list[SpaceOut])
def list_spaces(db: Session = Depends(get_db)) -> list[SpaceOut]:
    ensure_defaults(db)
    spaces = db.scalars(select(Space).order_by(Space.name)).all()
    return [space_out(space) for space in spaces]


@app.get("/threads", response_model=list[ThreadOut])
def list_threads(space_id: str | None = None, db: Session = Depends(get_db)) -> list[ThreadOut]:
    ensure_defaults(db)
    stmt = select(Thread).order_by(Thread.type, Thread.name)
    if space_id:
        stmt = stmt.where(Thread.space_id == space_id)
    return [thread_out(thread) for thread in db.scalars(stmt).all()]


@app.post("/threads", response_model=ThreadOut)
def create_thread(payload: ThreadCreate, db: Session = Depends(get_db)) -> ThreadOut:
    thread = Thread(
        space_id=payload.space_id,
        type=payload.type,
        name=payload.name,
        description=payload.description,
        aliases=payload.aliases,
    )
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return thread_out(thread)


@app.get("/capsules", response_model=list[CapsuleOut])
def list_capsules(space_id: str | None = None, limit: int = 50, db: Session = Depends(get_db)) -> list[CapsuleOut]:
    ensure_defaults(db)
    stmt = select(Capsule).order_by(desc(Capsule.captured_at)).limit(limit)
    if space_id:
        stmt = stmt.where(Capsule.space_id == space_id)
    return [capsule_out(capsule) for capsule in db.scalars(stmt).all()]


@app.get("/capsules/{capsule_id}", response_model=CapsuleOut)
def get_capsule(capsule_id: str, db: Session = Depends(get_db)) -> CapsuleOut:
    capsule = db.get(Capsule, capsule_id)
    if not capsule:
        raise HTTPException(status_code=404, detail="Capsule not found")
    return capsule_out(capsule)


@app.post("/capsules", response_model=CapsuleOut)
def capture_text(payload: CapsuleCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)) -> CapsuleOut:
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="Text is required")
    capsule = create_capsule(db, payload)
    background_tasks.add_task(process_capsule, capsule.id)
    return capsule_out(capsule)


@app.post("/capsules/upload", response_model=CapsuleOut)
async def capture_upload(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    space_id: str | None = Form(default=None),
    home_thread_id: str | None = Form(default=None),
    privacy_level: str = Form(default="normal"),
    allow_in_vaaani: bool = Form(default=True),
    pack_eligible: bool = Form(default=True),
    realtime_eligible: bool = Form(default=True),
    db: Session = Depends(get_db),
) -> CapsuleOut:
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    destination = settings.storage_dir / safe_filename(file.filename or "upload.bin")
    contents = await file.read()
    destination.write_bytes(contents)

    text = ""
    if Path(destination).suffix.lower() in {".txt", ".md", ".csv", ".log", ".json"}:
        text = contents.decode("utf-8", errors="ignore")
    else:
        text = f"Uploaded file: {file.filename}. Text extraction pending for this file type."

    capsule = create_capsule(
        db,
        CapsuleCreate(
            text=text,
            title=file.filename or "Uploaded file",
            source_type="file",
            source_app="web_upload",
            space_id=space_id,
            home_thread_id=home_thread_id,
            privacy_level=privacy_level,
            allow_in_vaaani=allow_in_vaaani,
            pack_eligible=pack_eligible,
            realtime_eligible=realtime_eligible,
            metadata={"original_filename": file.filename, "content_type": file.content_type, "raw_payload_path": str(destination)},
        ),
    )
    capsule.raw_payload_path = str(destination)
    db.commit()
    background_tasks.add_task(process_capsule, capsule.id)
    return capsule_out(capsule)


@app.get("/review", response_model=list[ReviewItemOut])
def list_review(status: str = "pending", db: Session = Depends(get_db)) -> list[ReviewItemOut]:
    stmt = select(ReviewItem).order_by(desc(ReviewItem.created_at))
    if status != "all":
        stmt = stmt.where(ReviewItem.status == status)
    return [review_out(item) for item in db.scalars(stmt).all()]


@app.post("/review/{review_id}", response_model=ReviewItemOut)
def decide_review(review_id: str, payload: ReviewDecision, db: Session = Depends(get_db)) -> ReviewItemOut:
    item = db.get(ReviewItem, review_id)
    if not item:
        raise HTTPException(status_code=404, detail="Review item not found")
    return review_out(approve_review_item(db, item, payload.status))


@app.get("/facts", response_model=list[FactOut])
def list_facts(status: str = "current", db: Session = Depends(get_db)) -> list[FactOut]:
    stmt = select(Fact).order_by(desc(Fact.updated_at))
    if status != "all":
        stmt = stmt.where(Fact.current_status == status)
    return [fact_out(fact) for fact in db.scalars(stmt).all()]


@app.get("/commitments")
def list_commitments(status: str = "open", db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    stmt = select(Commitment).order_by(desc(Commitment.updated_at))
    if status != "all":
        stmt = stmt.where(Commitment.status == status)
    return [
        {
            "id": item.id,
            "description": item.description,
            "status": item.status,
            "review_status": item.review_status,
            "confidence": item.confidence,
            "source_capsule_id": item.source_capsule_id,
        }
        for item in db.scalars(stmt).all()
    ]


@app.post("/ask", response_model=AskResponse)
async def ask_brain(payload: AskRequest, db: Session = Depends(get_db)) -> AskResponse:
    result = await answer_question(db, payload.query, payload.space_id, payload.thread_id)
    return AskResponse(**result)


@app.get("/graph", response_model=GraphResponse)
def graph(center_id: str | None = None, db: Session = Depends(get_db)) -> GraphResponse:
    edge_stmt = select(GraphEdge).where(GraphEdge.visible_in_graph.is_(True)).order_by(desc(GraphEdge.created_at)).limit(120)
    if center_id:
        edge_stmt = edge_stmt.where((GraphEdge.from_id == center_id) | (GraphEdge.to_id == center_id))
    edges = db.scalars(edge_stmt).all()

    node_ids = {edge.from_id for edge in edges} | {edge.to_id for edge in edges}
    nodes = [graph_node(db, node_id) for node_id in node_ids]
    return GraphResponse(
        nodes=nodes,
        edges=[
            GraphEdgeOut(
                id=edge.id,
                from_id=edge.from_id,
                to_id=edge.to_id,
                edge_type=edge.edge_type,
                strength=edge.strength,
                confidence=edge.confidence,
            )
            for edge in edges
        ],
    )


@app.post("/packs/prepare")
def prepare_pack(payload: PackPrepareRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    pack = prepare_pack_draft(db, payload.title, payload.space_id, payload.participant_names, payload.thread_ids)
    return {
        "id": pack.id,
        "title": pack.title,
        "scope": pack.scope,
        "selected_capsule_ids": pack.selected_capsule_ids,
        "selected_fact_ids": pack.selected_fact_ids,
        "selected_commitment_ids": pack.selected_commitment_ids,
        "expires_at": pack.expires_at,
    }


def safe_filename(name: str) -> str:
    return "".join(char if char.isalnum() or char in {".", "-", "_"} else "_" for char in name)


def space_out(space: Space) -> SpaceOut:
    return SpaceOut(
        id=space.id,
        name=space.name,
        description=space.description,
        default_realtime_eligible=space.default_realtime_eligible,
    )


def thread_out(thread: Thread) -> ThreadOut:
    return ThreadOut(
        id=thread.id,
        space_id=thread.space_id,
        type=thread.type,
        name=thread.name,
        description=thread.description,
        archived=thread.archived,
    )


def capsule_out(capsule: Capsule) -> CapsuleOut:
    return CapsuleOut(
        id=capsule.id,
        space_id=capsule.space_id,
        home_thread_id=capsule.home_thread_id,
        title=capsule.title,
        source_type=capsule.source_type,
        source_app=capsule.source_app,
        raw_text=capsule.raw_text,
        normalized_text=capsule.normalized_text,
        participants=capsule.participants or [],
        linked_thread_ids=capsule.linked_thread_ids or [],
        entity_mentions=capsule.entity_mentions or [],
        metadata=capsule.metadata_ or {},
        privacy_level=capsule.privacy_level,
        allow_in_vaaani=capsule.allow_in_vaaani,
        pack_eligible=capsule.pack_eligible,
        realtime_eligible=capsule.realtime_eligible,
        routing_status=capsule.routing_status,
        processing_status=capsule.processing_status,
        approval_state=capsule.approval_state,
        captured_at=capsule.captured_at,
    )


def review_out(item: ReviewItem) -> ReviewItemOut:
    return ReviewItemOut(
        id=item.id,
        space_id=item.space_id,
        capsule_id=item.capsule_id,
        item_type=item.item_type,
        title=item.title,
        body=item.body,
        payload=item.payload or {},
        impact_level=item.impact_level,
        status=item.status,
        created_at=item.created_at,
    )


def fact_out(fact: Fact) -> FactOut:
    return FactOut(
        id=fact.id,
        space_id=fact.space_id,
        subject_entity_id=fact.subject_entity_id,
        predicate=fact.predicate,
        object_value=fact.object_value,
        fact_type=fact.fact_type,
        certainty=fact.certainty,
        confidence=fact.confidence,
        impact_level=fact.impact_level,
        current_status=fact.current_status,
        source_capsule_id=fact.source_capsule_id,
    )


def graph_node(db: Session, node_id: str) -> GraphNode:
    if capsule := db.get(Capsule, node_id):
        return GraphNode(id=node_id, label=capsule.title, type="capsule")
    if entity := db.get(Entity, node_id):
        return GraphNode(id=node_id, label=entity.display_name, type=entity.type)
    if thread := db.get(Thread, node_id):
        return GraphNode(id=node_id, label=thread.name, type=thread.type)
    if fact := db.get(Fact, node_id):
        return GraphNode(id=node_id, label=f"{fact.predicate}: {fact.object_value[:40]}", type="fact")
    if commitment := db.get(Commitment, node_id):
        return GraphNode(id=node_id, label=commitment.description[:60], type="commitment")
    return GraphNode(id=node_id, label=node_id, type="unknown")
