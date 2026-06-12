"""Long-lived session for cache reuse across queries."""

from __future__ import annotations

import time
from typing import Any

from src.ai.embedder import Embedder
from src.ai.guardrails import SecurityViolation, validate
from src.ai.provider import LLMProvider, create_llm_provider
from src.cache.cache_bridge import CacheBridge
from src.database.connector import DatabaseConnector, create_connector
from src.database.introspector import SchemaIntrospector
from src.preflight import check_cache_lib, check_database, check_ollama
from src.ui import formatter, visualizer


class Session:
    """Owns cache, embedder, LLM, and DB connector for a CLI session."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        db_cfg = config["database"]
        ai_cfg = config["ai"]
        cache_cfg = config["cache"]

        check_cache_lib()
        check_database(db_cfg["path"])
        if ai_cfg.get("provider", "ollama") == "ollama":
            check_ollama(
                ai_cfg["ollama_url"],
                ai_cfg["llm_model"],
                timeout=min(int(ai_cfg.get("timeout", 120)), 10),
            )

        self.cache = CacheBridge(
            max_entries=cache_cfg["max_entries"],
            dimensions=ai_cfg["embedding_dimensions"],
            threshold=cache_cfg["similarity_threshold"],
        )
        self.embedder = Embedder(ai_cfg["embedding_model"], ai_cfg["embedding_dimensions"])
        self.llm: LLMProvider = create_llm_provider(ai_cfg)
        self.connector: DatabaseConnector = create_connector(
            db_cfg["type"], db_cfg["path"]
        )
        self.introspector = SchemaIntrospector(db_cfg["path"], db_cfg["type"])
        self._schema_cache: str | None = None

    def _schema(self) -> str:
        if self._schema_cache is None:
            self._schema_cache = self.introspector.serialize()
        return self._schema_cache

    def run_query(self, query: str) -> int:
        try:
            embed_start = time.perf_counter()
            embedding = self.embedder.embed(query)
            embed_ms = (time.perf_counter() - embed_start) * 1000

            lookup_start = time.perf_counter()
            sql, score, hit = self.cache.lookup(embedding)
            lookup_ms = (time.perf_counter() - lookup_start) * 1000

            llm_ms = 0.0
            if not hit:
                llm_start = time.perf_counter()
                sql = self.llm.generate(query, self._schema())
                validate(sql)
                self.cache.store(embedding, sql)
                llm_ms = (time.perf_counter() - llm_start) * 1000

            db_start = time.perf_counter()
            columns, rows = self.connector.execute(sql)
            db_ms = (time.perf_counter() - db_start) * 1000

            formatter.render_metrics(hit, llm_ms, db_ms)
            formatter.render_sql(sql, from_cache=hit)
            formatter.render_results(columns, rows)
            visualizer.render_chart(columns, rows)

            if not hit:
                formatter.console.print(
                    f"[dim]Embedding: {embed_ms:.1f}ms | Cache lookup: {lookup_ms:.1f}ms | "
                    f"Similarity: {score:.4f}[/dim]"
                )

            return 0

        except SecurityViolation as exc:
            formatter.render_error(f"Security guardrail triggered: {exc}")
            return 1
        except Exception as exc:
            formatter.render_error(str(exc))
            return 1

    def close(self) -> None:
        self.connector.close()
        self.cache.close()

    def __enter__(self) -> Session:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
