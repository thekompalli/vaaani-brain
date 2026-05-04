# Provider Strategy

## Qdrant

Use Qdrant as the Brain retrieval backbone. This replaces Onyx in the default architecture.

Vaaani pushes normalized Capsule chunks to Qdrant with metadata, then calls Qdrant search to retrieve source chunks for Ask Brain and Pack assembly. Vaaani still owns privacy filtering, current truth, Review, and Pack eligibility.

Preferred Qdrant Cloud config:

- `RETRIEVER_PROVIDER=qdrant`
- `QDRANT_MODE=cloud`
- `QDRANT_URL`
- `QDRANT_API_KEY`
- `QDRANT_COLLECTION=vaaani_capsules`

Local embedded fallback:

- `QDRANT_MODE=local`
- `QDRANT_PATH=./data/qdrant`

Qdrant Cloud is the better long-term default for Vaaani because the Brain needs to be available across web, mobile capture, and eventually real-time Pack assembly. The embedded local mode is still useful for offline development and quick tests.

## Cognee

Use Cognee as the Brain graph memory backbone. Our default mode is local open-source Cognee, not Cognee Cloud.

Vaaani sends structured memory statements and source context to Cognee. Cognee is used for relationship-aware recall, entity-centered map views, and graph summaries for Packs.

Local config:

- `COGNEE_MODE=local`
- `COGNEE_DATASET`
- `DATA_ROOT_DIRECTORY`
- `SYSTEM_ROOT_DIRECTORY`
- install with `pip install -e "apps/api[cognee]"`

Cognee does not require a Cognee API key when running locally. It does still need LLM and embedding providers.

Current preferred path: use Ollama's local API with an Ollama Cloud model for graph extraction, and Qwen3 embeddings through local Ollama:

- `LLM_PROVIDER=ollama`
- `LLM_MODEL=deepseek-v4-pro:cloud`
- `LLM_ENDPOINT=http://localhost:11434/v1`
- `LLM_API_KEY=ollama`
- `EMBEDDING_PROVIDER=ollama`
- `EMBEDDING_MODEL=qwen3-embedding:8b`
- `EMBEDDING_ENDPOINT=http://localhost:11434/api/embed`
- `EMBEDDING_DIMENSIONS=4096`
- `HUGGINGFACE_TOKENIZER=Qwen/Qwen3-Embedding-8B`

This requires:

- `ollama signin`
- `ollama pull deepseek-v4-pro:cloud`
- `ollama pull qwen3-embedding:8b`

The `LLM_API_KEY=ollama` value is only a local client placeholder; Ollama does not validate it.

Fully local no-cloud alternative:

- `LLM_PROVIDER=ollama`
- `LLM_MODEL=llama3.1:8b`
- `LLM_ENDPOINT=http://localhost:11434/v1`
- `LLM_API_KEY=ollama`

OpenRouter can also be used as a free hosted LLM path:

- `LLM_PROVIDER=custom`
- `LLM_MODEL=openrouter/minimax/minimax-m2.5:free`
- `LLM_ENDPOINT=https://openrouter.ai/api/v1`
- `LLM_API_KEY=<OPENROUTER_API_KEY>`

When changing embedding dimensions after data has already been indexed, prune/rebuild Cognee and Qdrant local vector collections before re-indexing.

## OpenRouter

Use OpenRouter for free/low-cost direct LLM calls in Vaaani's extraction and answering paths when desired.

Required config:

- `OPENROUTER_API_KEY`
- `OPENROUTER_BASE_URL`
- `OPENROUTER_CHAT_MODEL`

Embeddings are handled by Ollama/Qwen3 for Qdrant and Cognee.
