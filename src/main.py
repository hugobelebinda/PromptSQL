"""PromptSQL CLI entrypoint and pipeline orchestration."""

from __future__ import annotations

import argparse
import sys

from src.config import load_config
from src.session import Session
from src.ui import formatter


def run_query(query: str, config: dict, show_welcome: bool = True, session: Session | None = None) -> int:
    """Run a single query. Reuses session when provided (for cache hits)."""
    if show_welcome:
        formatter.render_welcome()

    owns_session = session is None
    if owns_session:
        session = Session(config)

    try:
        return session.run_query(query)
    finally:
        if owns_session:
            session.close()


def run_repl(config: dict) -> int:
    """Interactive REPL — cache persists across queries in this session."""
    formatter.render_welcome()
    formatter.console.print(
        "[dim]Interactive mode — type a question, or 'exit'/'quit' to leave. "
        "Repeat questions hit the cache within this session.[/dim]\n"
    )

    with Session(config) as session:
        while True:
            try:
                query = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                formatter.console.print()
                return 0

            if not query:
                continue
            if query.lower() in {"exit", "quit", "q"}:
                return 0

            rc = session.run_query(query)
            formatter.console.print()
            if rc != 0:
                continue


def main() -> None:
    parser = argparse.ArgumentParser(
        description="PromptSQL — natural language to SQL analytics CLI"
    )
    parser.add_argument("query", nargs="?", help="Natural language query")
    parser.add_argument(
        "--config",
        default="config.json",
        help="Path to config.json (default: config.json)",
    )
    parser.add_argument(
        "--no-welcome",
        action="store_true",
        help="Skip the welcome banner",
    )
    args = parser.parse_args()

    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError) as exc:
        formatter.render_error(str(exc))
        sys.exit(1)

    if not args.query:
        sys.exit(run_repl(config))

    sys.exit(
        run_query(
            args.query,
            config,
            show_welcome=not args.no_welcome,
        )
    )


if __name__ == "__main__":
    main()
