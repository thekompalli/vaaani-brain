# Vaaani Brain Architecture

## Role Split

Vaaani is the product and owns the Brain experience. Qdrant and Cognee are infrastructure inside the Brain.

```text
Vaaani Brain
  Vaaani control layer:
    Spaces, Threads, Capsules, metadata, review, privacy, facts, Packs
  Qdrant:
    semantic retrieval, indexed source chunks, metadata-filtered recall, citations
  Cognee:
    graph memory, entities, relationships, graph-aware recall, map data
```

## Ingestion

1. Capture creates a Capsule immediately.
2. Capsule receives routing, privacy, provenance, and lifecycle metadata.
3. A worker normalizes text and creates chunks.
4. Searchable content is pushed to Qdrant.
5. Extracted entities, facts, decisions, and commitments are pushed to Cognee.
6. High-impact changes become Review Items before updating current truth.

## Query

1. Vaaani determines scope: Space, Thread, Person, Project, or future Pack.
2. Qdrant retrieves relevant source chunks.
3. Cognee retrieves related graph context.
4. Vaaani merges with approved facts and commitments.
5. The LLM answers with citations and current-state warnings where needed.

## Phase 2 Readiness

The Brain is designed as a Pack factory. Every memory object carries eligibility metadata so the Real-Time Buddy can receive tightly scoped context.

The Buddy should only see:

- approved current facts,
- open commitments,
- relevant recent capsule excerpts,
- graph summaries,
- source citations,
- pack expiry and policy.

It should never query the full Brain directly during a call.
