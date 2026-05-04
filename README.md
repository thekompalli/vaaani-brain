# Vaaani

Vaaani is a privacy-aware AI memory and meeting assistant. Phase 1 is the Brain: a structured memory layer powered by Qdrant retrieval and Cognee graph memory, with Vaaani owning the product concepts, metadata, review state, and future Pack boundaries.

## Monorepo

- `apps/api` - FastAPI Brain API and orchestration layer.
- `apps/web` - Brain web UI for capture, inbox, review, ask, and graph-ready views.
- `docs` - Architecture, metadata contract, and provider integration notes.

## Local Setup

Docker is not required for the initial app shell. Qdrant Cloud is the preferred retrieval backend, and Cognee runs as a local Python package.

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -e apps/api
npm install --prefix apps/web
```

Create a Qdrant Cloud cluster, then put its URL and API key in `.env`:

```env
RETRIEVER_PROVIDER=qdrant
QDRANT_MODE=cloud
QDRANT_URL=https://YOUR-CLUSTER.cloud.qdrant.io
QDRANT_API_KEY=YOUR_QDRANT_API_KEY
QDRANT_COLLECTION=vaaani_capsules
```

For local-only development, switch `QDRANT_MODE=local` and set `QDRANT_PATH=./data/qdrant`.

For local open-source Cognee graph memory:

```bash
pip install -e "apps/api[cognee]"
```

Cognee does not need a Cognee API key locally. It does need an LLM/embedding backend. The `.env.example` is set up for Ollama's local API with `deepseek-v4-pro:cloud`, plus `qwen3-embedding:8b` for local embeddings.

```bash
ollama signin
ollama pull deepseek-v4-pro:cloud
ollama pull qwen3-embedding:8b
```

For a fully local no-cloud setup, switch `LLM_MODEL` to `llama3.1:8b` and run `ollama pull llama3.1:8b`. OpenRouter remains available as a hosted free-model alternative.

Run the API:

```bash
source .venv/bin/activate
uvicorn vaaani_api.main:app --reload --app-dir apps/api/src --port 8000
```

Run the web app:

```bash
npm run dev --prefix apps/web
```

Then open `http://localhost:5173`.

## Brain Flow

```text
Capture surface
  -> Vaaani Capsule + metadata
  -> normalized text
  -> Qdrant searchable document/chunks
  -> Cognee graph memory
  -> Vaaani review/current truth
  -> future Pack snapshots for Real-Time Buddy
```

Vaaani stores raw evidence and product state. Qdrant retrieves source chunks. Cognee provides relationship memory. The future Real-Time Buddy will only receive scoped Pack snapshots, never unrestricted Brain access.
