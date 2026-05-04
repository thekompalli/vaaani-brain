from __future__ import annotations

import json
import re
from typing import Any

import httpx

from vaaani_api.config import Settings


class OpenRouterLLM:
    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def configured(self) -> bool:
        return bool(self.settings.openrouter_api_key)

    async def chat(self, messages: list[dict[str, Any]], temperature: float = 0.2) -> str:
        if not self.configured:
            return ""

        payload: dict[str, Any] = {
            "model": self.settings.openrouter_chat_model,
            "messages": messages,
            "temperature": temperature,
        }
        if self.settings.openrouter_enable_reasoning:
            payload["extra_body"] = {"reasoning": {"enabled": True}}

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{self.settings.openrouter_base_url.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.settings.openrouter_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"].get("content", "")

    async def extract_memory(self, text: str) -> dict[str, Any]:
        if not self.configured:
            return heuristic_extract(text)

        system = (
            "You extract structured memory for Vaaani Brain. Return strict JSON only. "
            "High-impact means money, deadlines, commitments, legal, medical, identity merge, privacy, or current truth changes."
        )
        user = {
            "text": text[:12000],
            "schema": {
                "entities": [{"type": "person|org|project|topic", "name": "string", "confidence": 0}],
                "facts": [
                    {
                        "subject": "string|null",
                        "predicate": "string",
                        "object_value": "string",
                        "fact_type": "preference|constraint|status|budget|deadline|relationship|risk",
                        "confidence": 0,
                        "impact_level": "low|medium|high",
                    }
                ],
                "commitments": [
                    {
                        "owner": "string|null",
                        "beneficiary": "string|null",
                        "description": "string",
                        "due_text": "string|null",
                        "confidence": 0,
                        "impact_level": "low|medium|high",
                    }
                ],
                "decisions": [{"description": "string", "confidence": 0, "impact_level": "low|medium|high"}],
            },
        }
        content = await self.chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(user)},
            ],
            temperature=0.0,
        )
        try:
            return json.loads(strip_json(content))
        except json.JSONDecodeError:
            fallback = heuristic_extract(text)
            fallback["llm_parse_error"] = content[:500]
            return fallback


def strip_json(content: str) -> str:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?", "", content)
        content = re.sub(r"```$", "", content)
    start = content.find("{")
    end = content.rfind("}")
    if start >= 0 and end >= start:
        return content[start : end + 1]
    return content


def heuristic_extract(text: str) -> dict[str, Any]:
    people: list[dict[str, Any]] = []
    seen = set()
    for match in re.finditer(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b", text):
        name = match.group(1)
        if name.lower() in {"I", "We", "The", "This", "That", "Friday", "Monday", "Tuesday", "Wednesday", "Thursday"}:
            continue
        if name not in seen:
            seen.add(name)
            people.append({"type": "person", "name": name, "confidence": 45})

    facts: list[dict[str, Any]] = []
    commitments: list[dict[str, Any]] = []
    lowered = text.lower()
    if "budget" in lowered or "$" in text:
        facts.append(
            {
                "subject": None,
                "predicate": "budget_context",
                "object_value": text[:220],
                "fact_type": "budget",
                "confidence": 45,
                "impact_level": "high",
            }
        )
    if any(word in lowered for word in ["promise", "promised", "send", "follow up", "follow-up", "by friday", "deadline"]):
        commitments.append(
            {
                "owner": None,
                "beneficiary": None,
                "description": text[:220],
                "due_text": "detected in text" if "friday" in lowered or "deadline" in lowered else None,
                "confidence": 45,
                "impact_level": "medium",
            }
        )

    return {"entities": people[:8], "facts": facts, "commitments": commitments, "decisions": []}

