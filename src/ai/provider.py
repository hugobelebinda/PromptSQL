"""LLM provider abstraction for SQL generation."""

from __future__ import annotations

import re
from typing import Protocol

import requests

from src.ai.prompt import SYSTEM_PROMPT, build_fix_message, build_user_message


class LLMProvider(Protocol):
    def generate(self, user_query: str, schema_context: str) -> str: ...

    def generate_fix(
        self,
        user_query: str,
        schema_context: str,
        failed_sql: str,
        error_message: str,
    ) -> str: ...


class OllamaProvider:
    """Local Ollama chat API provider."""

    def __init__(self, ollama_url: str, model: str, timeout: int = 120) -> None:
        self.ollama_url = ollama_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def generate(self, user_query: str, schema_context: str) -> str:
        user_message = build_user_message(user_query, schema_context)
        try:
            response = requests.post(
                f"{self.ollama_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_message},
                    ],
                    "stream": False,
                    "options": {"temperature": 0.1},
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.exceptions.ConnectionError as exc:
            raise RuntimeError(
                f"Ollama is unreachable at {self.ollama_url}. "
                "Ensure Ollama is running (`ollama serve`) and the model is pulled."
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise RuntimeError(
                f"Ollama request timed out after {self.timeout}s."
            ) from exc
        except requests.exceptions.HTTPError as exc:
            body = ""
            if exc.response is not None:
                try:
                    body = exc.response.text[:200]
                except Exception:
                    pass
            status = exc.response.status_code if exc.response is not None else "unknown"
            detail = f" — {body}" if body else ""
            raise RuntimeError(
                f"Ollama returned HTTP {status}{detail}. "
                f"Check that model '{self.model}' is pulled."
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise RuntimeError(f"Ollama request failed: {exc}") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise RuntimeError("Ollama returned a non-JSON response.") from exc

        if payload.get("error"):
            raise RuntimeError(f"Ollama error: {payload['error']}")

        message = payload.get("message") or {}
        raw = (message.get("content") or payload.get("response") or "").strip()
        if not raw:
            raise RuntimeError("Ollama returned an empty SQL response.")

        return clean_sql(raw)

    def generate_fix(
        self,
        user_query: str,
        schema_context: str,
        failed_sql: str,
        error_message: str,
    ) -> str:
        user_message = build_fix_message(
            user_query, schema_context, failed_sql, error_message
        )
        try:
            response = requests.post(
                f"{self.ollama_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_message},
                    ],
                    "stream": False,
                    "options": {"temperature": 0.1},
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as exc:
            raise RuntimeError(f"Ollama fix request failed: {exc}") from exc

        payload = response.json()
        if payload.get("error"):
            raise RuntimeError(f"Ollama error: {payload['error']}")

        message = payload.get("message") or {}
        raw = (message.get("content") or payload.get("response") or "").strip()
        if not raw:
            raise RuntimeError("Ollama returned an empty SQL fix.")

        return clean_sql(raw)


class APILLMProvider:
    """Stub for future remote API LLM integration."""

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        raise NotImplementedError(
            "Remote API LLM provider is not yet implemented. Use ai.provider=ollama."
        )

    def generate(self, user_query: str, schema_context: str) -> str:
        raise NotImplementedError

    def generate_fix(
        self,
        user_query: str,
        schema_context: str,
        failed_sql: str,
        error_message: str,
    ) -> str:
        raise NotImplementedError


def create_llm_provider(ai_cfg: dict) -> LLMProvider:
    provider = ai_cfg.get("provider", "ollama")
    if provider == "ollama":
        return OllamaProvider(
            ollama_url=ai_cfg["ollama_url"],
            model=ai_cfg["llm_model"],
            timeout=int(ai_cfg.get("timeout", 120)),
        )
    if provider == "api":
        return APILLMProvider()
    raise ValueError(f"Unsupported AI provider: {provider}")


def clean_sql(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:sql)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)

    match = re.search(
        r"(SELECT\b.+?;)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if match:
        text = match.group(1)

    return text.strip().rstrip(";") + ";"
