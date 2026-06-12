"""Backward-compatible re-export of OllamaProvider."""

from __future__ import annotations

from src.ai.provider import OllamaProvider, clean_sql

LLMClient = OllamaProvider

__all__ = ["LLMClient", "OllamaProvider", "clean_sql"]
