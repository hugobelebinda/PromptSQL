"""Tests for Ollama LLM provider."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.ai.provider import OllamaProvider, clean_sql, create_llm_provider


def test_clean_sql_extracts_select():
    raw = "Here is the query:\n```sql\nSELECT id FROM users;\n```"
    assert clean_sql(raw) == "SELECT id FROM users;"


def test_clean_sql_from_prose():
    raw = "Sure! SELECT name FROM products WHERE category = 'Books';"
    assert clean_sql(raw) == "SELECT name FROM products WHERE category = 'Books';"


@patch("src.ai.provider.requests.post")
def test_ollama_provider_success(mock_post):
    mock_post.return_value = MagicMock(
        status_code=200,
        json=lambda: {"message": {"content": "SELECT 1;"}},
        raise_for_status=MagicMock(),
    )
    provider = OllamaProvider("http://localhost:11434", "test-model")
    sql = provider.generate("count users", "Table: users [id: INTEGER]")
    assert sql == "SELECT 1;"
    payload = mock_post.call_args.kwargs["json"]
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][1]["role"] == "user"


@patch("src.ai.provider.requests.post")
def test_ollama_provider_connection_error(mock_post):
    mock_post.side_effect = requests.exceptions.ConnectionError()
    provider = OllamaProvider("http://localhost:11434", "test-model")
    with pytest.raises(RuntimeError, match="unreachable"):
        provider.generate("q", "schema")


@patch("src.ai.provider.requests.post")
def test_ollama_provider_timeout(mock_post):
    mock_post.side_effect = requests.exceptions.Timeout()
    provider = OllamaProvider("http://localhost:11434", "test-model", timeout=5)
    with pytest.raises(RuntimeError, match="timed out"):
        provider.generate("q", "schema")


@patch("src.ai.provider.requests.post")
def test_ollama_provider_empty_response(mock_post):
    mock_post.return_value = MagicMock(
        status_code=200,
        json=lambda: {"message": {"content": ""}},
        raise_for_status=MagicMock(),
    )
    provider = OllamaProvider("http://localhost:11434", "test-model")
    with pytest.raises(RuntimeError, match="empty"):
        provider.generate("q", "schema")


@patch("src.ai.provider.requests.post")
def test_ollama_provider_error_field(mock_post):
    mock_post.return_value = MagicMock(
        status_code=200,
        json=lambda: {"error": "model not found"},
        raise_for_status=MagicMock(),
    )
    provider = OllamaProvider("http://localhost:11434", "test-model")
    with pytest.raises(RuntimeError, match="model not found"):
        provider.generate("q", "schema")


def test_create_llm_provider_ollama():
    provider = create_llm_provider(
        {
            "provider": "ollama",
            "ollama_url": "http://localhost:11434",
            "llm_model": "test",
            "timeout": 30,
        }
    )
    assert isinstance(provider, OllamaProvider)


@patch("src.ai.provider.requests.post")
def test_ollama_provider_generate_fix(mock_post):
    mock_post.return_value = MagicMock(
        status_code=200,
        json=lambda: {"message": {"content": "SELECT id FROM users;"}},
        raise_for_status=MagicMock(),
    )
    provider = OllamaProvider("http://localhost:11434", "test-model")
    sql = provider.generate_fix("q", "schema", "SELECT bad;", "no such column")
    assert sql == "SELECT id FROM users;"


def test_create_llm_provider_api_stub():
    with pytest.raises(NotImplementedError):
        create_llm_provider({"provider": "api"})
