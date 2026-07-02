"""PromptSQL CLI entrypoint and pipeline orchestration."""

from __future__ import annotations

import argparse
import sys

from src.config import load_config
from src.query_options import QueryOptions
from src.session import Session
from src.ui import formatter


def _build_options(args: argparse.Namespace) -> QueryOptions:
    output_format = "table"
    if args.json:
        output_format = "json"
    elif args.csv:
        output_format = "csv"
    return QueryOptions(
        dry_run=args.dry_run,
        explain=args.explain,
        output_format=output_format,
    )


def run_query(
    query: str,
    config: dict,
    show_welcome: bool = True,
    session: Session | None = None,
    options: QueryOptions | None = None,
) -> int:
    """Run a single query. Reuses session when provided (for cache hits)."""
    if show_welcome:
        formatter.render_welcome()

    owns_session = session is None
    if owns_session:
        session = Session(config)

    try:
        return session.run_query(query, options=options)
    finally:
        if owns_session:
            session.close()


def run_repl(config: dict) -> int:
    """Interactive REPL — cache persists across queries in this session."""
    formatter.render_welcome()
    formatter.console.print(
        "[dim]Interactive mode — type a question, or 'exit'/'quit' to leave. "
        "Commands: !history[/dim]\n"
    )

    history: list[str] = []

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
            if query.lower() in {"!history", "history"}:
                if not history:
                    formatter.console.print("[dim]No queries yet.[/dim]")
                else:
                    for i, item in enumerate(history, start=1):
                        formatter.console.print(f"[dim]{i}.[/dim] {item}")
                continue

            history.append(query)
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
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate SQL without executing it",
    )
    parser.add_argument(
        "--explain",
        action="store_true",
        help="Include EXPLAIN QUERY PLAN output",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON on stdout",
    )
    parser.add_argument(
        "--csv",
        action="store_true",
        help="Output results as CSV on stdout",
    )
    args = parser.parse_args()

    if args.json and args.csv:
        formatter.render_error("Use only one of --json or --csv.")
        sys.exit(1)

    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError) as exc:
        formatter.render_error(str(exc))
        sys.exit(1)

    options = _build_options(args)

    if not args.query:
        sys.exit(run_repl(config))

    sys.exit(
        run_query(
            args.query,
            config,
            show_welcome=not args.no_welcome,
            options=options,
        )
    )


if __name__ == "__main__":
    main()
