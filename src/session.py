"""Long-lived session for cache reuse across queries."""

from __future__ import annotations

import time
from typing import Any

from src.chart_intent import wants_chart
from src.ai.embedder import Embedder
from src.ai.guardrails import SecurityViolation, validate
from src.ai.provider import LLMProvider, create_llm_provider
from src.ai.schema_validator import SchemaValidationError, validate_against_schema
from src.cache.cache_bridge import CacheBridge
from src.database.connector import DatabaseConnector, create_connector
from src.database.introspector import SchemaIntrospector
from src.output import emit_csv, emit_json
from src.preflight import check_cache_lib, check_database, check_ollama
from src.query_options import QueryOptions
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

        self.max_sql_retries = int(ai_cfg.get("max_sql_retries", 2))
        charts_cfg = config.get("charts", {})
        self.chart_display = charts_cfg.get("display", "ascii")
        self.chart_open_viewer = bool(charts_cfg.get("open_viewer", False))
        self.chart_save_png = bool(charts_cfg.get("save_png", False))
        self.chart_save_dir = charts_cfg.get("save_dir")
        self.cache = CacheBridge(
            max_entries=cache_cfg["max_entries"],
            dimensions=ai_cfg["embedding_dimensions"],
            threshold=cache_cfg["similarity_threshold"],
            persistence_path=cache_cfg.get("persistence_path"),
        )
        self.embedder = Embedder(ai_cfg["embedding_model"], ai_cfg["embedding_dimensions"])
        self.llm: LLMProvider = create_llm_provider(ai_cfg)
        self.connector: DatabaseConnector = create_connector(
            db_cfg["type"], db_cfg["path"]
        )
        self.introspector = SchemaIntrospector(db_cfg["path"], db_cfg["type"])
        self._schema_cache: str | None = None
        self._schema_map_cache: dict[str, set[str]] | None = None

    def _schema(self) -> str:
        if self._schema_cache is None:
            self._schema_cache = self.introspector.serialize()
        return self._schema_cache

    def _schema_map(self) -> dict[str, set[str]]:
        if self._schema_map_cache is None:
            self._schema_map_cache = self.introspector.get_schema_map()
        return self._schema_map_cache

    def _validate_sql(self, sql: str) -> str:
        sql = validate(sql)
        return validate_against_schema(sql, self._schema_map())

    def _generate_sql(self, query: str) -> tuple[str, float]:
        llm_start = time.perf_counter()
        sql = self.llm.generate(query, self._schema())
        self._validate_sql(sql)
        llm_ms = (time.perf_counter() - llm_start) * 1000
        return sql, llm_ms

    def _execute_with_retry(
        self, query: str, sql: str, allow_retry: bool, llm_ms: float
    ) -> tuple[str, float, list[str], list[tuple[Any, ...]]]:
        retries_left = self.max_sql_retries if allow_retry else 0
        current_sql = sql

        while True:
            try:
                columns, rows = self.connector.execute(current_sql)
                return current_sql, llm_ms, columns, rows
            except RuntimeError as exc:
                if retries_left <= 0 or not str(exc).startswith("SQL execution failed"):
                    raise
                retries_left -= 1
                fix_start = time.perf_counter()
                current_sql = self.llm.generate_fix(
                    query,
                    self._schema(),
                    current_sql,
                    str(exc),
                )
                self._validate_sql(current_sql)
                llm_ms += (time.perf_counter() - fix_start) * 1000

    def run_query(self, query: str, options: QueryOptions | None = None) -> int:
        options = options or QueryOptions()
        machine_output = options.output_format in {"json", "csv"}

        try:
            embed_start = time.perf_counter()
            embedding = self.embedder.embed(query)
            embed_ms = (time.perf_counter() - embed_start) * 1000

            lookup_start = time.perf_counter()
            sql, score, hit = self.cache.lookup(embedding)
            lookup_ms = (time.perf_counter() - lookup_start) * 1000

            if not hit:
                sql, llm_ms = self._generate_sql(query)
            else:
                llm_ms = 0.0

            if options.dry_run:
                if machine_output:
                    emit_json(query, sql, [], [], from_cache=hit)
                else:
                    formatter.render_metrics(hit, llm_ms, 0.0)
                    formatter.render_sql(sql, from_cache=hit)
                    formatter.console.print("[dim]Dry run — SQL not executed.[/dim]")
                return 0

            db_start = time.perf_counter()
            sql, llm_ms, columns, rows = self._execute_with_retry(
                query, sql, allow_retry=not hit, llm_ms=llm_ms
            )
            db_ms = (time.perf_counter() - db_start) * 1000

            if not hit:
                self.cache.store(embedding, sql)

            explain_rows: list[tuple[Any, ...]] | None = None
            if options.explain:
                _, explain_rows = self.connector.explain(sql)

            if options.output_format == "json":
                emit_json(
                    query,
                    sql,
                    columns,
                    rows,
                    from_cache=hit,
                    explain_rows=explain_rows,
                )
                return 0

            if options.output_format == "csv":
                emit_csv(columns, rows)
                return 0

            formatter.render_metrics(hit, llm_ms, db_ms)
            formatter.render_sql(sql, from_cache=hit)
            formatter.render_results(columns, rows)
            visualizer.render_chart(
                columns,
                rows,
                want_chart=wants_chart(query),
                display=self.chart_display,
                open_viewer=self.chart_open_viewer,
                save_dir=self.chart_save_dir,
                save_png=self.chart_save_png,
            )

            if explain_rows is not None:
                formatter.render_results(
                    ["id", "parent", "notused", "detail"],
                    explain_rows,
                )

            if not hit:
                formatter.console.print(
                    f"[dim]Embedding: {embed_ms:.1f}ms | Cache lookup: {lookup_ms:.1f}ms | "
                    f"Similarity: {score:.4f}[/dim]"
                )

            return 0

        except SecurityViolation as exc:
            if not machine_output:
                formatter.render_error(f"Security guardrail triggered: {exc}")
            return 1
        except SchemaValidationError as exc:
            if not machine_output:
                formatter.render_error(f"Schema validation failed: {exc}")
            return 1
        except Exception as exc:
            if not machine_output:
                formatter.render_error(str(exc))
            return 1

    def close(self) -> None:
        self.connector.close()
        self.cache.close()

    def __enter__(self) -> Session:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
