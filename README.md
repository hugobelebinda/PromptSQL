# PromptSQL

Natural-language analytics CLI: plain English → SQL → SQLite results in the terminal.

**Stack:** Python (orchestration, embeddings, UI) + C (vector cache) + Ollama (local LLM) + Sentence Transformers (embeddings).

> **Agent handoff:** This README is the source of truth for project state. Read **Current status**, **Architecture**, and **Roadmap / not yet implemented** before making changes. Run `make test` after any code change. Do not commit `.venv/`, `mock_analytics.db`, or `libcache.so`.

---

## Current status (v1.0)

### Implemented

| Area | Status |
|------|--------|
| Text-to-SQL pipeline | Ollama `/api/chat`, SQLite execution, Rich terminal UI |
| Vector cache | C cosine-similarity engine + Python ctypes bridge |
| Cache persistence | JSON file at `cache.persistence_path`, survives across `./psql` runs |
| Session / REPL | `./psql` with no args → interactive loop; cache hits within session |
| Security guardrails | Regex + sqlglot AST — SELECT-only, blocks destructive keywords |
| Schema-aware validation | Rejects unknown tables/columns before execution (`schema_validator.py`) |
| SQL self-correction | On execution error, LLM fixes SQL up to `max_sql_retries` times |
| Schema introspection | Row counts, sample rows, FKs, hints from `schema_hints.json` |
| CLI output modes | `--dry-run`, `--explain`, `--json`, `--csv`, `--no-welcome` |
| REPL history | `!history` or `history` lists questions in current session |
| Preflight checks | Cache lib, DB file, Ollama model availability |
| Config | Validated `config.json`, paths resolved from project root |
| Mock database | 150k users, 2k products, 1.2M transactions (tiered pricing) |
| Tests + CI | 44 unit/integration tests; GitHub Actions on push |

### Stubbed / not implemented

| Area | Location | Notes |
|------|----------|-------|
| Remote API LLM | `src/ai/provider.py` → `APILLMProvider` | Raises `NotImplementedError`; wire OpenAI/Groq here |
| PostgreSQL | `src/database/connector.py` → `PostgresConnector` | Stub only; needs `psycopg2` + introspector |
| Bring-your-own-DB CLI flag | — | Only via editing `config.json` today |
| Result summarization | — | Optional 2nd LLM call not built |
| Eval / benchmark suite | — | No canonical 50-question regression set yet |
| `pyproject.toml` / pip install | — | Launch via `./psql` only |

---

## Quick start

```bash
git clone https://github.com/hugobelebinda/PromptSQL.git
cd PromptSQL

python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

make build
python sandbox/generate_mock_db.py

ollama serve
ollama pull deepseek-coder:6.7b   # or set llm_model to a model you have

chmod +x psql
./psql                                                          # interactive REPL
./psql "Compare total units bought by user status" --no-welcome # one-shot
```

The launcher `psql` is **not** the PostgreSQL client — it runs `python -m src.main` and auto-uses `.venv/bin/python` when present.

**First run is slow** (~30s): Sentence Transformers downloads `all-MiniLM-L6-v2` on first embed.

---

## Query pipeline

```
User question
    │
    ▼
Embed (Sentence Transformers, 384-dim, normalized)
    │
    ▼
Vector cache lookup (C, cosine similarity)
    │
    ├─ HIT ──────────────────────────────┐
    │                                    │
    └─ MISS                                │
         │                                 │
         ▼                                 │
    Schema introspection (text for LLM)    │
         │                                 │
         ▼                                 │
    Ollama LLM → generate SQL              │
         │                                 │
         ▼                                 │
    validate(): regex + sqlglot AST        │
         │                                 │
         ▼                                 │
    validate_against_schema(): tables/cols │
         │                                 │
         ▼                                 │
    Execute SQL (SQLite, read-only)        │
         │                                 │
         ├─ execution error?              │
         │     └─ LLM generate_fix()      │
         │         (up to max_sql_retries) │
         │                                 │
         ▼                                 ▼
    Store in cache (on success, if miss) ◄─┘
         │
         ▼
    Render: metrics + table + chart
    (or --json / --csv / --dry-run / --explain)
```

**Cache persistence:** On session close, entries save to `cache.persistence_path`. Next `./psql` run loads them on startup.

**Cache store timing:** SQL is cached only after successful execution (not on generation), so bad SQL is not persisted.

---

## CLI reference

### Modes

| Invocation | Behavior |
|------------|----------|
| `./psql` | Interactive REPL; cache + history persist for session |
| `./psql "question"` | One-shot query; session ends after (cache still saved to disk) |

### Flags

| Flag | Effect |
|------|--------|
| `--config PATH` | Config file (default: `config.json`) |
| `--no-welcome` | Skip ASCII banner |
| `--dry-run` | Generate + validate SQL; do not execute |
| `--explain` | Append `EXPLAIN QUERY PLAN` output (table mode only) |
| `--json` | JSON on stdout: `{query, sql, from_cache, columns, rows, explain?}` |
| `--csv` | CSV on stdout (columns + rows only) |

`--json` and `--csv` are mutually exclusive.

### REPL commands

| Input | Effect |
|-------|--------|
| `exit`, `quit`, `q` | Leave REPL |
| `!history`, `history` | Print numbered list of questions this session |
| Ctrl+C / Ctrl+D | Exit REPL |

### Examples

```bash
./psql "top 5 most expensive transactions" --no-welcome
./psql "count users by region" --dry-run
./psql "total revenue by category" --json
./psql "active users" --csv > users.csv
./psql "slow query check" --explain
```

---

## Configuration

File: [`config.json`](config.json). Paths are resolved relative to the **project root** (`src/config.py`).

```json
{
  "database": {
    "type": "sqlite",
    "path": "./sandbox/mock_analytics.db"
  },
  "ai": {
    "provider": "ollama",
    "ollama_url": "http://localhost:11434",
    "llm_model": "deepseek-coder:6.7b",
    "embedding_model": "all-MiniLM-L6-v2",
    "embedding_dimensions": 384,
    "timeout": 120,
    "max_sql_retries": 2
  },
  "cache": {
    "similarity_threshold": 0.95,
    "max_entries": 1000,
    "persistence_path": "./src/cache/vector_cache.json"
  }
}
```

| Key | Default | Description |
|-----|---------|-------------|
| `database.type` | `sqlite` | Only `sqlite` works today |
| `database.path` | `./sandbox/mock_analytics.db` | Absolute path after normalization |
| `ai.provider` | `ollama` | `ollama` or `api` (stub) |
| `ai.ollama_url` | `http://localhost:11434` | Ollama base URL |
| `ai.llm_model` | `deepseek-coder:6.7b` | Must be pulled via `ollama pull` |
| `ai.embedding_model` | `all-MiniLM-L6-v2` | Sentence Transformers model |
| `ai.embedding_dimensions` | `384` | Must match embedding model output |
| `ai.timeout` | `120` | Ollama HTTP timeout (seconds) |
| `ai.max_sql_retries` | `2` | LLM fix attempts after execution errors |
| `cache.similarity_threshold` | `0.95` | Min cosine similarity for cache hit (0–1) |
| `cache.max_entries` | `1000` | Max cached query/SQL pairs |
| `cache.persistence_path` | `./src/cache/vector_cache.json` | Disk cache; gitignored |

**Environment variables:**

| Variable | Purpose |
|----------|---------|
| `PROMPTSQL_CACHE_LIB` | Override path to `libcache.so` |

---

## Architecture

### Entry points

| File | Role |
|------|------|
| [`psql`](psql) | Bash launcher → `.venv/bin/python -m src.main` |
| [`src/main.py`](src/main.py) | Argparse, REPL loop, delegates to `Session` |
| [`src/session.py`](src/session.py) | **Core orchestrator** — embed, cache, LLM, validate, execute, render |

### Python modules

| Module | Role |
|--------|------|
| [`src/config.py`](src/config.py) | Load/validate config; resolve paths from project root |
| [`src/preflight.py`](src/preflight.py) | Check `libcache.so`, DB file, Ollama `/api/tags` + model |
| [`src/query_options.py`](src/query_options.py) | `QueryOptions` dataclass (`dry_run`, `explain`, `output_format`) |
| [`src/output.py`](src/output.py) | `--json` and `--csv` emitters |
| [`src/ai/embedder.py`](src/ai/embedder.py) | `SentenceTransformer` wrapper; 384-dim normalized vectors |
| [`src/ai/provider.py`](src/ai/provider.py) | `LLMProvider` protocol; `OllamaProvider` (`/api/chat`); `APILLMProvider` stub |
| [`src/ai/llm_client.py`](src/ai/llm_client.py) | Back-compat alias: `LLMClient = OllamaProvider` |
| [`src/ai/prompt.py`](src/ai/prompt.py) | System prompt, few-shot examples, `build_fix_message()` |
| [`src/ai/guardrails.py`](src/ai/guardrails.py) | Layer 1 regex + Layer 2 sqlglot AST; `SecurityViolation` |
| [`src/ai/schema_validator.py`](src/ai/schema_validator.py) | Layer 3: unknown table/column check via sqlglot |
| [`src/database/introspector.py`](src/database/introspector.py) | Schema text for LLM + `get_schema_map()` for validation |
| [`src/database/connector.py`](src/database/connector.py) | Read-only SQLite (`mode=ro` URI); `explain()` helper |
| [`src/cache/cache_bridge.py`](src/cache/cache_bridge.py) | ctypes wrapper; JSON persistence load/save |
| [`src/ui/formatter.py`](src/ui/formatter.py) | Rich welcome banner, metrics, SQL panel, results table |
| [`src/ui/visualizer.py`](src/ui/visualizer.py) | plotext bar charts (2-col numeric results only) |

### C cache engine

| File | Role |
|------|------|
| [`src/cache/engine.c`](src/cache/engine.c) | In-memory vector store, `cache_add` / `cache_lookup` / `free_cache` |
| [`src/cache/engine.h`](src/cache/engine.h) | C API header |
| [`src/cache/utils.c`](src/cache/utils.c) | Cosine similarity math |
| `src/cache/libcache.so` | **Built artifact** — `make build`; gitignored |

Persistence is implemented in **Python** (`cache_bridge.py` writes JSON), not in C.

---

## Project structure

```
PromptSQL/
├── psql                         # CLI launcher
├── config.json                  # Runtime configuration
├── Makefile                     # build, test, clean
├── requirements.txt             # Python deps (includes pytest)
├── conftest.py                  # pytest path + integration marker
├── .gitignore
├── .github/workflows/test.yml   # CI: build + generate DB + pytest
│
├── src/
│   ├── main.py                  # CLI + REPL
│   ├── session.py               # Pipeline orchestration
│   ├── config.py
│   ├── preflight.py
│   ├── query_options.py
│   ├── output.py
│   ├── ai/
│   │   ├── embedder.py
│   │   ├── provider.py          # Ollama + API stub
│   │   ├── llm_client.py        # re-export
│   │   ├── prompt.py
│   │   ├── guardrails.py
│   │   └── schema_validator.py
│   ├── cache/
│   │   ├── engine.c / engine.h / utils.c
│   │   ├── cache_bridge.py
│   │   └── libcache.so          # gitignored, make build
│   ├── database/
│   │   ├── connector.py
│   │   └── introspector.py
│   └── ui/
│       ├── formatter.py
│       └── visualizer.py
│
├── sandbox/
│   ├── generate_mock_db.py      # Creates mock_analytics.db
│   ├── schema_hints.json        # Column semantics for LLM prompts
│   └── mock_analytics.db        # gitignored (~100MB+)
│
└── tests/
    ├── test_cache.py
    ├── test_cache_persistence.py
    ├── test_cli.py
    ├── test_config.py
    ├── test_database.py
    ├── test_guardrails.py
    ├── test_integration.py      # @pytest.mark.integration, needs Ollama
    ├── test_llm_client.py
    ├── test_pipeline.py
    ├── test_schema_validator.py
    └── test_session.py
```

---

## Mock database

Generate: `python sandbox/generate_mock_db.py` (seed `42`, reproducible).

### Tables

**`users`** — 150,000 rows

| Column | Type | Values |
|--------|------|--------|
| `id` | INTEGER PK | 1–150,000 |
| `status` | TEXT | `active`, `inactive`, `churned` |
| `region` | TEXT | `Western`, `Eastern`, `Northern`, `Southern` |
| `created_at` | TEXT | ISO dates ~2020–2024 |

**`products`** — 2,000 rows (tiered pricing)

| Tier | IDs | `unit_price` range |
|------|-----|-------------------|
| Standard | 1–1400 | $5 – $500 |
| Premium | 1401–1800 | $500 – $5,000 |
| Luxury | 1801–2000 | $5,000 – $25,000 |

Categories: `Electronics`, `Apparel`, `Home`, `Sports`, `Books`, `Luxury`, `Jewelry`.

**`transactions`** — 1,200,000 rows

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER PK | |
| `user_id` | INTEGER FK → `users.id` | |
| `product_id` | INTEGER FK → `products.id` | |
| `quantity` | INTEGER | 1–12 (fewer for luxury) |
| `total_price` | REAL | `unit_price × qty` ± 3% |
| `order_date` | TEXT | ISO dates 2020–2024 |

### Schema hints for LLM

[`sandbox/schema_hints.json`](sandbox/schema_hints.json) documents aliases (`users` = customers, `transactions` = orders) and column semantics. Loaded by `SchemaIntrospector` and referenced in [`src/ai/prompt.py`](src/ai/prompt.py).

---

## Security model

Three validation layers before SQL runs:

1. **Regex** ([`guardrails.py`](src/ai/guardrails.py)) — blocks `DROP`, `DELETE`, `ALTER`, `GRANT`, `TRUNCATE`, `UPDATE`
2. **AST** (sqlglot) — only `SELECT` (incl. subqueries, unions)
3. **Schema** ([`schema_validator.py`](src/ai/schema_validator.py)) — tables/columns must exist in live DB

SQLite opens **read-only** (`file:...?mode=ro`) so analytics queries cannot mutate data.

Failed security checks: terminal bell + `[SECURITY BREACH]` on stderr.

---

## Development

```bash
make build          # gcc → src/cache/libcache.so
make test           # build + pytest -m "not integration"  (44 tests)
make clean          # remove .so, __pycache__, .pytest_cache
```

```bash
# All tests including live Ollama (slow, needs ollama serve)
.venv/bin/python -m pytest tests/ -v
.venv/bin/python -m pytest tests/ -m integration -v
```

### CI

[`.github/workflows/test.yml`](.github/workflows/test.yml): Python 3.12 → `pip install` → `make build` → `generate_mock_db.py` → `pytest -m "not integration"`.

### Git — do not commit

Per [`.gitignore`](.gitignore):

- `.venv/` (PyTorch/CUDA libs are **gigabytes**)
- `sandbox/mock_analytics.db` (+ `-wal`, `-shm`)
- `src/cache/libcache.so`, `vector_cache.json`
- `__pycache__/`, `.pytest_cache/`

Repo history was cleaned to a single ~30 KB commit. Never `git add .venv`.

---

## Roadmap (suggested next work for agents)

Priority order from product impact:

1. **Remote API LLM** — implement `APILLMProvider` in `provider.py` (OpenAI/Groq); add `api_key`, `api_model` to config
2. **PostgreSQL** — implement `PostgresConnector` + introspector; add `psycopg2-binary` to requirements
3. **`--db` CLI flag** — override `database.path` without editing config
4. **Eval harness** — `tests/eval/` with ~20–50 canonical questions + expected SQL patterns
5. **Schema validation on cache hits** — re-validate if DB schema may have changed
6. **Result summarization** — optional natural-language answer after table
7. **`pyproject.toml`** — `pip install -e .` entry point `promptsql`
8. **Docker Compose** — Ollama + app + auto-generate mock DB

### How to add a new LLM provider

1. Implement `generate()` and `generate_fix()` on a class matching `LLMProvider` in [`src/ai/provider.py`](src/ai/provider.py)
2. Register in `create_llm_provider()` for a new `ai.provider` value
3. Add config keys + defaults in [`src/config.py`](src/config.py) `normalize_config()`
4. Mock HTTP in [`tests/test_llm_client.py`](tests/test_llm_client.py)

### How to change prompts

Edit [`src/ai/prompt.py`](src/ai/prompt.py) — `SYSTEM_PROMPT`, `FEW_SHOT_EXAMPLES`, `build_user_message()`, `build_fix_message()`.

### How to change cache behavior

- Threshold / max entries: `config.json`
- Persistence format: [`src/cache/cache_bridge.py`](src/cache/cache_bridge.py) `_save_to_disk` / `_load_from_disk`
- C engine limits: [`src/cache/engine.c`](src/cache/engine.c) (SQL buffer is 8192 bytes in bridge)

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Cache library not found` | `make build` |
| `Database not found` | `python sandbox/generate_mock_db.py` |
| `Ollama is unreachable` | `ollama serve`; check `ai.ollama_url` |
| `Model '…' not found` | `ollama pull <model>` or change `ai.llm_model` |
| `Schema validation failed: Unknown column` | LLM hallucinated a column; retry may fix via `max_sql_retries` |
| `SQL execution failed` | Auto-retries with `generate_fix`; increase `max_sql_retries` |
| Slow first query | Embedding model cold start; subsequent queries faster |
| Cache never hits | Lower `similarity_threshold` slightly; ensure `persistence_path` is set |
| `git push` hangs / huge upload | Never commit `.venv/` — see Git section |
| Tests fail on DB | Run `python sandbox/generate_mock_db.py` first |

---

## Dependencies

[`requirements.txt`](requirements.txt):

| Package | Purpose |
|---------|---------|
| `sentence-transformers` | Local embeddings (pulls PyTorch transitively) |
| `requests` | Ollama HTTP client |
| `sqlglot` | SQL parsing for guardrails + schema validator |
| `rich` | Terminal UI |
| `plotext` | ASCII charts |
| `pyfiglet` | Welcome banner |
| `pytest` | Tests |
| `pydantic` | Listed but **unused** — candidate for config models |

System: **Python 3.10+**, **gcc**, **Ollama**.

---

## License

Personal project — no LICENSE file yet. Add MIT/Apache before wider distribution.
