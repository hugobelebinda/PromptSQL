# PromptSQL

Natural-language analytics CLI that turns plain English questions into SQL, runs them against a database, and renders results in the terminal — with charts, timing metrics, and a session-scoped vector cache so repeat questions skip the LLM within an interactive session.

Everything runs locally: embeddings via Sentence Transformers, SQL generation via [Ollama](https://ollama.com), and a C shared library for sub-millisecond cache lookups.

## What it does

You type a question like:

```bash
./psql "Compare the total units bought by customers grouped by user status"
```

Or start interactive mode:

```bash
./psql
> Compare the total units bought by customers grouped by user status
> Compare the total units bought by customers grouped by user status   # Cache HIT
```

PromptSQL:

1. Embeds your question into a 384-dimensional vector
2. Searches an in-memory cache for a semantically similar past query
3. On a **cache miss**, sends the question + database schema to Ollama and generates SQL
4. Validates the SQL through two security layers (regex + AST)
5. Executes the query against SQLite
6. Prints a formatted table, optional chart, and timing breakdown

**Cache hits** work within an interactive `./psql` session (no disk persistence in v1). One-shot `./psql "question"` invocations always start with an empty cache.

## Prerequisites

| Requirement | Purpose |
|---|---|
| **Python 3.10+** | CLI, embeddings, DB layer, UI |
| **gcc** | Compiles the C vector cache (`libcache.so`) |
| **Ollama** | Local LLM inference ([install](https://ollama.com/download)) |
| **~2 GB disk** | Embedding model download + mock DB |

## Quick start

```bash
# 1. Clone and enter the project
git clone <your-repo-url>
cd PromptSQL

# 2. Create a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Build the C cache engine
make build

# 5. Generate the mock analytics database (~500k rows)
python sandbox/generate_mock_db.py

# 6. Start Ollama and pull the LLM model
ollama serve          # if not already running
ollama pull deepseek-coder:6.7b

# 7. Run interactive mode or a one-shot query
chmod +x psql
./psql                                                          # REPL
./psql "Compare the total units bought by customers grouped by user status"
```

The `psql` launcher script automatically uses `.venv/bin/python` when a venv exists. Run it from the project directory (`./psql`) — it is not the PostgreSQL `psql` client.

## Query pipeline

```
User question
    │
    ▼
Embed (Sentence Transformers, all-MiniLM-L6-v2)
    │
    ▼
Vector cache lookup (C, cosine similarity) ──► HIT? ──► reuse cached SQL
    │                                              │
    │ MISS                                         │
    ▼                                              │
Schema introspection + Ollama LLM                   │
    │                                              │
    ▼                                              │
Security guardrails (regex + sqlglot AST)           │
    │                                              │
    ▼                                              │
Store in cache ◄──────────────────────────────────┘
    │
    ▼
Execute SQL (SQLite) → format table + chart
```

## Architecture

### Python (~70%)

| Module | Role |
|---|---|
| `src/main.py` | CLI entrypoint, REPL, one-shot mode |
| `src/session.py` | Long-lived cache, embedder, LLM, DB for a session |
| `src/config.py` | Config load, validation, path resolution |
| `src/preflight.py` | Startup checks (cache lib, DB, Ollama) |
| `src/ai/embedder.py` | Local sentence embeddings via Sentence Transformers |
| `src/ai/provider.py` | LLM provider abstraction (Ollama v1, API stub) |
| `src/ai/prompt.py` | SQLite prompts with few-shot examples |
| `src/ai/guardrails.py` | Blocks destructive SQL and non-SELECT statements |
| `src/database/introspector.py` | Schema + row counts + samples for LLM context |
| `src/database/connector.py` | Read-only SQLite execution |
| `src/cache/cache_bridge.py` | ctypes wrapper around the C shared library |
| `src/ui/formatter.py` | Rich terminal tables, panels, and metrics |
| `src/ui/visualizer.py` | ASCII charts via plotext |

### C (~30%)

| File | Role |
|---|---|
| `src/cache/engine.c` | In-memory vector store with cosine-similarity lookup |
| `src/cache/utils.c` | Dot-product / normalization helpers |
| `src/cache/libcache.so` | Compiled shared library (built by `make`, not committed) |

## Project structure

```
PromptSQL/
├── psql                    # Bash launcher → python -m src.main
├── config.json             # Database, AI, and cache settings
├── Makefile                # build / test / clean
├── requirements.txt        # Python dependencies
├── conftest.py             # pytest configuration
│
├── src/
│   ├── main.py             # CLI and pipeline
│   ├── session.py          # Session-scoped cache + components
│   ├── config.py           # Config loading
│   ├── preflight.py        # Startup checks
│   ├── ai/                 # Embeddings, LLM, guardrails, prompts
│   ├── cache/              # C engine + Python bridge
│   ├── database/           # Connector and schema introspection
│   └── ui/                 # Terminal formatting and charts
│
├── sandbox/
│   ├── generate_mock_db.py # Creates mock_analytics.db (gitignored)
│   └── schema_hints.json   # Column semantics for LLM context
│
└── tests/
    ├── test_guardrails.py
    ├── test_cache.py
    ├── test_pipeline.py
    ├── test_database.py
    ├── test_llm_client.py
    ├── test_cli.py
    └── test_config.py
```

## Mock database

`sandbox/generate_mock_db.py` creates a SQLite database with three tables:

- **users** — `id`, `status` (active/inactive/churned), `region`, `created_at`
- **products** — `id`, `name`, `category`, `unit_price`
- **transactions** — `user_id`, `product_id`, `quantity`, `total_price`, `order_date`

Roughly 500k transaction rows are generated with a fixed seed for reproducibility. The database file (`sandbox/mock_analytics.db`) is gitignored — regenerate it locally with the script above.

## Configuration

Edit `config.json`:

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
    "timeout": 120
  },
  "cache": {
    "similarity_threshold": 0.95,
    "max_entries": 1000
  }
}
```

| Key | Description |
|---|---|
| `database.path` | Path to your SQLite file (resolved relative to project root) |
| `ai.provider` | `ollama` (local) or `api` (stub, not yet implemented) |
| `ai.ollama_url` | Ollama API base URL |
| `ai.llm_model` | Model tag (must be pulled via `ollama pull`) |
| `ai.timeout` | Ollama request timeout in seconds |
| `ai.embedding_model` | Sentence Transformers model name |
| `cache.similarity_threshold` | Minimum cosine similarity for a cache hit (0–1) |
| `cache.max_entries` | Maximum cached query/SQL pairs per session |

Pass a custom config with:

```bash
./psql "your question" --config path/to/config.json
```

## Security guardrails

Generated SQL passes two layers before execution:

1. **Regex** — blocks `DROP`, `DELETE`, `ALTER`, `GRANT`, `TRUNCATE`, `UPDATE`
2. **AST (sqlglot)** — ensures only `SELECT` statements (including subqueries and unions) are allowed

A failed check triggers a terminal bell and a `[SECURITY BREACH]` message.

## Development

```bash
make build         # Compile libcache.so
make test          # Build + run pytest (excludes integration tests)
make clean         # Remove build artifacts and pytest cache
```

Run all tests including optional Ollama integration tests:

```bash
.venv/bin/python -m pytest tests/ -v
.venv/bin/python -m pytest tests/ -m integration -v   # requires Ollama
```

Run the CLI without the welcome banner:

```bash
./psql "your question" --no-welcome
```

Override the cache library path (useful when testing builds):

```bash
export PROMPTSQL_CACHE_LIB=./src/cache/libcache.so
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `Cache library not found` | Run `make build` |
| `Database not found` | Run `python sandbox/generate_mock_db.py` |
| `Ollama is unreachable` | Start Ollama (`ollama serve`) and confirm the URL in `config.json` |
| `Model not found` | Run `ollama pull deepseek-coder:6.7b` |
| Slow first query | Expected: embedding model and LLM load on first run |
| Cache never hits | Use interactive `./psql` and ask the same question twice in one session |
| Cache never hits (one-shot) | Expected in v1 — cache is session-scoped, not persisted to disk |

## License

Personal project — add a license file if you plan to open-source it.
