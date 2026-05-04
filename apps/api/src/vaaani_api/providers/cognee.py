from __future__ import annotations

import importlib.util
import os
from typing import Any

import httpx

from vaaani_api.config import Settings


class CogneeClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def configured(self) -> bool:
        if self.settings.cognee_service_url:
            return True
        return self.settings.cognee_mode in {"local", "python"} and importlib.util.find_spec("cognee") is not None

    async def remember(self, text: str, metadata: dict[str, Any]) -> dict[str, Any]:
        if self.settings.cognee_service_url:
            headers = {"Content-Type": "application/json"}
            if self.settings.cognee_api_key:
                headers["Authorization"] = f"Bearer {self.settings.cognee_api_key}"
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(
                    f"{self.settings.cognee_service_url.rstrip('/')}/remember",
                    headers=headers,
                    json={"text": text, "dataset": self.settings.cognee_dataset, "metadata": metadata},
                )
                if response.status_code == 404:
                    return {"status": "unavailable", "reason": "Cognee service endpoint shape needs deployment-specific wiring"}
                response.raise_for_status()
                return {"status": "remembered", "response": response.json()}

        try:
            configure_local_cognee_env(self.settings)
            ready = await local_backend_ready()
            if not ready["ready"]:
                return {"status": "skipped", "reason": ready["reason"]}
            import cognee  # type: ignore
        except ImportError:
            return {"status": "skipped", "reason": "cognee package not installed and COGNEE_SERVICE_URL not configured"}

        await cognee.remember(text, dataset_name=self.settings.cognee_dataset)
        return {"status": "remembered", "mode": "python"}

    async def recall(self, query: str) -> dict[str, Any]:
        if self.settings.cognee_service_url:
            headers = {"Content-Type": "application/json"}
            if self.settings.cognee_api_key:
                headers["Authorization"] = f"Bearer {self.settings.cognee_api_key}"
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(
                    f"{self.settings.cognee_service_url.rstrip('/')}/recall",
                    headers=headers,
                    json={"query": query, "datasets": [self.settings.cognee_dataset]},
                )
                if response.status_code == 404:
                    return {"status": "unavailable", "results": []}
                response.raise_for_status()
                return {"status": "ok", "results": response.json()}

        try:
            configure_local_cognee_env(self.settings)
            ready = await local_backend_ready()
            if not ready["ready"]:
                return {"status": "skipped", "reason": ready["reason"], "results": []}
            import cognee  # type: ignore
        except ImportError:
            return {"status": "skipped", "reason": "cognee package not installed", "results": []}

        results = await cognee.recall(query_text=query, datasets=[self.settings.cognee_dataset], only_context=True)
        return {"status": "ok", "results": results}


def configure_local_cognee_env(settings: Settings) -> None:
    os.environ.setdefault("DATA_ROOT_DIRECTORY", settings.cognee_data_root_directory)
    os.environ.setdefault("SYSTEM_ROOT_DIRECTORY", settings.cognee_system_root_directory)

    if settings.openrouter_api_key:
        os.environ.setdefault("LLM_PROVIDER", "custom")
        os.environ.setdefault("LLM_MODEL", f"openrouter/{settings.openrouter_chat_model}")
        os.environ.setdefault("LLM_ENDPOINT", settings.openrouter_base_url)
        os.environ.setdefault("LLM_API_KEY", settings.openrouter_api_key)
    else:
        os.environ.setdefault("LLM_PROVIDER", settings.cognee_llm_provider)
        os.environ.setdefault("LLM_MODEL", settings.cognee_llm_model)
        os.environ.setdefault("LLM_ENDPOINT", settings.cognee_llm_endpoint)
        os.environ.setdefault("LLM_API_KEY", settings.cognee_llm_api_key)

    os.environ.setdefault("EMBEDDING_PROVIDER", settings.cognee_embedding_provider)
    os.environ.setdefault("EMBEDDING_MODEL", settings.cognee_embedding_model)
    os.environ.setdefault("EMBEDDING_ENDPOINT", settings.cognee_embedding_endpoint)
    os.environ.setdefault("EMBEDDING_DIMENSIONS", settings.cognee_embedding_dimensions)
    os.environ.setdefault("EMBEDDING_BATCH_SIZE", settings.cognee_embedding_batch_size)
    os.environ.setdefault("HUGGINGFACE_TOKENIZER", settings.cognee_huggingface_tokenizer)


async def local_backend_ready() -> dict[str, Any]:
    provider = os.environ.get("LLM_PROVIDER", "").lower()
    if provider != "ollama":
        return {"ready": True}

    endpoint = os.environ.get("LLM_ENDPOINT", "http://localhost:11434/v1").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            response = await client.get(f"{endpoint}/models")
            if response.status_code < 500:
                return {"ready": True}
    except httpx.HTTPError:
        pass
    return {"ready": False, "reason": f"Ollama LLM endpoint is not reachable at {endpoint}; start Ollama and pull {os.environ.get('LLM_MODEL', 'llama3.1:8b')}"}
