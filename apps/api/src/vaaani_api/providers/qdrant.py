from __future__ import annotations

import hashlib
import uuid
from typing import Any

import httpx

from vaaani_api.config import Settings


class QdrantRetriever:
    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def configured(self) -> bool:
        try:
            import qdrant_client  # noqa: F401
        except ImportError:
            return False
        if self.settings.retriever_provider != "qdrant":
            return False
        if self.settings.qdrant_mode.lower() == "cloud":
            return bool(self.settings.qdrant_url and self.settings.qdrant_api_key)
        return True

    @property
    def status(self) -> dict[str, Any]:
        mode = self.settings.qdrant_mode.lower()
        if self.settings.retriever_provider != "qdrant":
            return {"configured": False, "mode": mode, "reason": "RETRIEVER_PROVIDER is not qdrant"}
        try:
            import qdrant_client  # noqa: F401
        except ImportError:
            return {"configured": False, "mode": mode, "reason": "qdrant-client is not installed"}
        if mode == "cloud" and not self.settings.qdrant_url:
            return {"configured": False, "mode": mode, "reason": "QDRANT_URL is required for Qdrant Cloud"}
        if mode == "cloud" and not self.settings.qdrant_api_key:
            return {"configured": False, "mode": mode, "reason": "QDRANT_API_KEY is required for Qdrant Cloud"}
        return {
            "configured": True,
            "mode": mode,
            "collection": self.settings.qdrant_collection,
            "location": self.settings.qdrant_url or self.settings.qdrant_path,
        }

    async def index_chunks(self, *, capsule: Any, chunks: list[dict[str, Any]]) -> dict[str, Any]:
        if not self.configured:
            return {"status": "skipped", "reason": "qdrant-client is not installed or RETRIEVER_PROVIDER is not qdrant"}
        if not chunks:
            return {"status": "skipped", "reason": "no chunks to index"}

        ready = await embedding_backend_ready(self.settings)
        if not ready["ready"]:
            return {"status": "skipped", "reason": ready["reason"]}

        vectors = await embed_texts(self.settings, [chunk["text"] for chunk in chunks])
        client = self._client()
        try:
            self._ensure_collection(client)
            from qdrant_client import models

            points = []
            for chunk, vector in zip(chunks, vectors, strict=True):
                points.append(
                    models.PointStruct(
                        id=stable_point_id(chunk["id"]),
                        vector=vector,
                        payload={
                            "capsule_id": capsule.id,
                            "chunk_id": chunk["id"],
                            "title": capsule.title,
                            "text": chunk["text"],
                            "space_id": capsule.space_id,
                            "home_thread_id": capsule.home_thread_id,
                            "linked_thread_ids": capsule.linked_thread_ids or [],
                            "source_type": capsule.source_type,
                            "source_app": capsule.source_app,
                            "participants": capsule.participants or [],
                            "privacy_level": capsule.privacy_level,
                            "allow_in_vaaani": capsule.allow_in_vaaani,
                            "pack_eligible": capsule.pack_eligible,
                            "realtime_eligible": capsule.realtime_eligible,
                            "approval_state": capsule.approval_state,
                            "captured_at": capsule.captured_at.isoformat() if capsule.captured_at else None,
                        },
                    )
                )

            client.upsert(collection_name=self.settings.qdrant_collection, points=points)
            return {"status": "indexed", "points": len(points), "collection": self.settings.qdrant_collection}
        finally:
            client.close()

    async def search(self, query: str, *, filters: dict[str, Any] | None = None, limit: int = 8) -> dict[str, Any]:
        if not self.configured:
            return {"status": "skipped", "reason": "qdrant-client is not installed or RETRIEVER_PROVIDER is not qdrant", "results": []}

        ready = await embedding_backend_ready(self.settings)
        if not ready["ready"]:
            return {"status": "skipped", "reason": ready["reason"], "results": []}

        vectors = await embed_texts(self.settings, [query])
        client = self._client()
        try:
            self._ensure_collection(client)
            query_filter = build_filter(filters or {})
            response = client.query_points(
                collection_name=self.settings.qdrant_collection,
                query=vectors[0],
                query_filter=query_filter,
                limit=limit,
                with_payload=True,
            )
            results = []
            for point in response.points:
                payload = point.payload or {}
                results.append(
                    {
                        "capsule_id": payload.get("capsule_id"),
                        "chunk_id": payload.get("chunk_id"),
                        "title": payload.get("title") or "Untitled memory",
                        "excerpt": payload.get("text") or "",
                        "score": float(point.score or 0),
                        "retriever": "qdrant",
                    }
                )
            return {"status": "ok", "results": results}
        finally:
            client.close()

    def _client(self) -> Any:
        from qdrant_client import QdrantClient

        if self.settings.qdrant_mode.lower() == "cloud":
            if not self.settings.qdrant_url:
                raise RuntimeError("QDRANT_URL is required when QDRANT_MODE=cloud")
            if not self.settings.qdrant_api_key:
                raise RuntimeError("QDRANT_API_KEY is required when QDRANT_MODE=cloud")
            return QdrantClient(url=self.settings.qdrant_url, api_key=self.settings.qdrant_api_key)
        return QdrantClient(path=self.settings.qdrant_path)

    def _ensure_collection(self, client: Any) -> None:
        from qdrant_client import models

        try:
            collection = client.get_collection(self.settings.qdrant_collection)
            current_size = collection.config.params.vectors.size
            if current_size == int(self.settings.cognee_embedding_dimensions):
                return
            client.delete_collection(self.settings.qdrant_collection)
        except Exception:  # noqa: BLE001 - create collection if missing or stale
            pass

        client.create_collection(
            collection_name=self.settings.qdrant_collection,
            vectors_config=models.VectorParams(
                size=int(self.settings.cognee_embedding_dimensions),
                distance=models.Distance.COSINE,
            ),
        )


async def embedding_backend_ready(settings: Settings) -> dict[str, Any]:
    if settings.cognee_embedding_provider != "ollama":
        return {"ready": True}

    endpoint = settings.cognee_embedding_endpoint.rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            response = await client.post(endpoint, json={"model": settings.cognee_embedding_model, "input": "ping"})
            if 200 <= response.status_code < 300:
                return {"ready": True}
            return {"ready": False, "reason": f"Ollama embedding endpoint returned {response.status_code}; pull {settings.cognee_embedding_model}"}
    except httpx.HTTPError:
        return {
            "ready": False,
            "reason": f"Ollama embedding endpoint is not reachable at {endpoint}; start Ollama and pull {settings.cognee_embedding_model}",
        }


async def embed_texts(settings: Settings, texts: list[str]) -> list[list[float]]:
    if settings.cognee_embedding_provider != "ollama":
        raise RuntimeError(f"Unsupported embedding provider for QdrantRetriever: {settings.cognee_embedding_provider}")

    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(
            settings.cognee_embedding_endpoint.rstrip("/"),
            json={"model": settings.cognee_embedding_model, "input": texts},
        )
        response.raise_for_status()
        data = response.json()
        return data["embeddings"]


def build_filter(filters: dict[str, Any]) -> Any:
    from qdrant_client import models

    conditions = []
    for key in ["space_id", "home_thread_id", "privacy_level"]:
        value = filters.get(key)
        if value:
            conditions.append(models.FieldCondition(key=key, match=models.MatchValue(value=value)))

    for key in ["allow_in_vaaani", "pack_eligible", "realtime_eligible"]:
        value = filters.get(key)
        if value is not None:
            conditions.append(models.FieldCondition(key=key, match=models.MatchValue(value=bool(value))))

    if not conditions:
        return None
    return models.Filter(must=conditions)


def stable_point_id(value: str) -> str:
    digest = hashlib.sha1(value.encode("utf-8")).hexdigest()
    return str(uuid.UUID(digest[:32]))
