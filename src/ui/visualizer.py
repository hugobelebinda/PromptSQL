"""Terminal chart rendering with plotext."""

from __future__ import annotations

from typing import Any

import plotext as plt
from rich.console import Console

console = Console()


def render_chart(columns: list[str], rows: list[tuple[Any, ...]]) -> None:
    """Render a bar chart when results look like a label + numeric aggregate."""
    if not columns or not rows:
        return

    if len(columns) != 2:
        console.print(
            "[dim]Chart skipped: need exactly 2 columns (label + numeric value).[/dim]"
        )
        return

    labels: list[str] = []
    values: list[float] = []

    for row in rows:
        try:
            labels.append(str(row[0]))
            values.append(float(row[1]))
        except (TypeError, ValueError):
            console.print(
                "[dim]Chart skipped: second column must be numeric.[/dim]"
            )
            return

    if not values:
        return

    plt.clear_figure()
    plt.theme("dark")
    plt.bar(labels, values)
    plt.title(f"{columns[1]} by {columns[0]}")
    plt.xlabel(columns[0])
    plt.ylabel(columns[1])

    console.print()
    console.print(f"[bright_blue]Chart:[/bright_blue] {columns[1]} by {columns[0]}")
    plt.show()
    console.print()
