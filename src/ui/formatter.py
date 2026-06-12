"""Terminal UI layout using Rich."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pyfiglet
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console()

BLUE = "bright_blue"
GREY = "bright_black"
WHITE = "white"
DIM = "dim"


def render_welcome() -> None:
    """Render a Copilot-style welcome banner in black/grey/blue."""
    cwd = os.getcwd().replace(str(Path.home()), "~", 1)
    ascii_art = pyfiglet.figlet_format("PromptSQL", font="slant")

    lines = ascii_art.rstrip("\n").split("\n")
    art_text = Text()
    for i, line in enumerate(lines):
        art_text.append(line + ("\n" if i < len(lines) - 1 else ""), style=BLUE)

    top_left = Text("┌", style=GREY)
    top_right = Text("┐", style=GREY)
    bottom_left = Text("└", style=GREY)
    bottom_right = Text("┘", style=GREY)

    welcome_label = Text("Welcome to ", style=WHITE)
    version_label = Text("CLI v1.0", style=DIM)

    console.print()
    width = max(len(line) for line in lines) + 4

    console.print(top_left, end="")
    console.print(welcome_label, end="")
    console.print(Text("PromptSQL", style=BLUE), end="")
    console.print(" " * max(1, width - len("Welcome to PromptSQL") - 2), end="")
    console.print(top_right)
    console.print(art_text, end="")
    console.print(" " * max(1, width - len("CLI v1.0") - 2), end="")
    console.print(version_label)
    console.print(bottom_left, end="")
    console.print(Text(f" {cwd}", style=DIM), end="")
    console.print(" " * max(1, width - len(cwd) - 4), end="")
    console.print(bottom_right)
    console.print(Text("─" * console.width, style=GREY))
    console.print(
        Text("> Run ", style=DIM),
        Text("./psql", style=BLUE),
        Text(" for interactive mode, or pass a question directly", style=DIM),
    )
    console.print(
        Text("> e.g. ", style=DIM),
        Text('"Show total sales by region"', style=BLUE),
    )
    console.print()


def render_metrics(cache_hit: bool, llm_ms: float, db_ms: float) -> None:
    cache_label = "[Cache: HIT]" if cache_hit else "[Cache: MISS]"
    cache_style = "bold green" if cache_hit else "bold yellow"
    metrics = Text()
    metrics.append(cache_label, style=cache_style)
    metrics.append(f" [LLM Generation: {llm_ms:.0f}ms]", style=BLUE)
    metrics.append(f" [DB Query Execution: {db_ms:.0f}ms]", style=GREY)
    console.print(metrics)
    console.print()


def render_sql(sql: str, from_cache: bool) -> None:
    source = "cache" if from_cache else "LLM"
    panel = Panel(
        sql,
        title=f"[{BLUE}]Generated SQL[/{BLUE}] ({source})",
        border_style=GREY,
        box=box.ROUNDED,
    )
    console.print(panel)
    console.print()


def render_results(columns: list[str], rows: list[tuple[Any, ...]]) -> None:
    if not columns:
        console.print("[dim]Query returned no columns.[/dim]")
        return

    table = Table(
        title="Query Results",
        box=box.SIMPLE_HEAVY,
        border_style=GREY,
        header_style=BLUE,
    )
    for col in columns:
        table.add_column(col)
    for row in rows[:50]:
        table.add_row(*[str(v) for v in row])
    if len(rows) > 50:
        table.caption = f"Showing 50 of {len(rows)} rows"
    console.print(table)
    console.print()


def render_error(message: str) -> None:
    console.print(Panel(message, title="Error", border_style="red"))
