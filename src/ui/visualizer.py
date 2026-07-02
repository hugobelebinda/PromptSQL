"""Chart rendering: ASCII bars (default), optional PNG inline or file export."""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

import plotext as plt
from rich.console import Console

console = Console()

_FILE_DPI = 150
_INLINE_IMAGE_WIDTH = 60
_INLINE_IMAGE_HEIGHT = 20


def render_chart(
    columns: list[str],
    rows: list[tuple[Any, ...]],
    *,
    want_chart: bool = False,
    display: str = "ascii",
    open_viewer: bool = False,
    save_dir: str | None = None,
    save_png: bool = False,
) -> None:
    """Render a bar chart from tabular query results."""
    if not columns or not rows:
        return

    series = _extract_series(columns, rows)
    if series is None:
        if want_chart or display in {"file", "inline"}:
            console.print(
                "[dim]Chart skipped: need at least one label column and one numeric column.[/dim]"
            )
        return

    labels, values, label_col, value_col = series

    if display == "file":
        _render_matplotlib_file(
            labels,
            values,
            label_col,
            value_col,
            open_viewer=open_viewer,
            save_dir=save_dir,
        )
    elif display == "inline" and _graphics_inline_available():
        _render_inline_png(
            labels,
            values,
            label_col,
            value_col,
            save_png=save_png,
            save_dir=save_dir,
        )
    else:
        _render_plotext(labels, values, label_col, value_col)


def _graphics_inline_available() -> bool:
    """True only for Kitty/iTerm2-style protocols — BlockImage is too blurry."""
    try:
        from term_image.image import BlockImage, auto_image_class

        return auto_image_class() is not BlockImage
    except Exception:
        return False


def _extract_series(
    columns: list[str],
    rows: list[tuple[Any, ...]],
) -> tuple[list[str], list[float], str, str] | None:
    axes = _pick_chart_axes(columns, rows)
    if axes is None:
        return None

    label_idx, value_idx = axes
    labels: list[str] = []
    values: list[float] = []

    for row in rows:
        try:
            labels.append(str(row[label_idx]))
            values.append(float(row[value_idx]))
        except (TypeError, ValueError, IndexError):
            return None

    if not values:
        return None
    return labels, values, columns[label_idx], columns[value_idx]


def _pick_chart_axes(
    columns: list[str],
    rows: list[tuple[Any, ...]],
) -> tuple[int, int] | None:
    if len(columns) < 2:
        return None

    numeric_indices = [
        index for index in range(len(columns)) if _column_is_numeric(rows, index)
    ]
    if not numeric_indices:
        return None

    value_idx = numeric_indices[-1]
    label_idx = 0 if value_idx != 0 else 1
    return label_idx, value_idx


def _column_is_numeric(rows: list[tuple[Any, ...]], index: int) -> bool:
    for row in rows:
        try:
            float(row[index])
        except (TypeError, ValueError, IndexError):
            return False
    return True


def _short_label(label: str, max_len: int = 10) -> str:
    if len(label) <= max_len:
        return label
    return f"{label[: max_len - 1]}…"


def _compact_number(value: float, _pos: object) -> str:
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if abs(value) >= 1_000:
        return f"{value / 1_000:.0f}k"
    return f"{value:.0f}"


def _build_bar_chart_figure(
    labels: list[str],
    values: list[float],
    label_col: str,
    value_col: str,
):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as pyplot
    from matplotlib.ticker import FuncFormatter

    display_labels = [_short_label(label) for label in labels]
    bar_count = max(len(labels), 1)
    fig_w = min(max(bar_count * 1.4, 8.0), 14.0)

    figure, axis = pyplot.subplots(figsize=(fig_w, 5.5))
    axis.bar(display_labels, values, color="#5B9BD5", edgecolor="#1F4E79", linewidth=0.8)
    axis.set_title(f"{value_col} by {label_col}", fontsize=14, fontweight="bold", pad=12)
    axis.set_xlabel(label_col, fontsize=12)
    axis.set_ylabel(value_col, fontsize=12)
    axis.tick_params(axis="x", rotation=35, labelsize=11)
    axis.tick_params(axis="y", labelsize=11)
    axis.yaxis.set_major_formatter(FuncFormatter(_compact_number))
    axis.grid(axis="y", linestyle="--", alpha=0.25)
    figure.tight_layout()
    return figure, pyplot


def _figure_to_png_bytes(figure, pyplot, *, dpi: int) -> bytes:
    buffer = BytesIO()
    figure.savefig(buffer, format="png", dpi=dpi, bbox_inches="tight")
    pyplot.close(figure)
    return buffer.getvalue()


def _render_inline_png(
    labels: list[str],
    values: list[float],
    label_col: str,
    value_col: str,
    *,
    save_png: bool,
    save_dir: str | None,
) -> None:
    figure, pyplot = _build_bar_chart_figure(labels, values, label_col, value_col)
    png_bytes = _figure_to_png_bytes(figure, pyplot, dpi=_FILE_DPI)

    console.print()
    console.print(f"[bright_blue]Chart:[/bright_blue] {value_col} by {label_col}")

    if not _draw_png_inline(png_bytes):
        _render_plotext(labels, values, label_col, value_col, show_header=False)
        return

    if save_png:
        path = _write_png_file(png_bytes, save_dir)
        console.print(f"[dim]Also saved:[/dim] {path}")

    console.print()


def _draw_png_inline(png_bytes: bytes) -> bool:
    try:
        from PIL import Image
        from term_image.image import AutoImage, KittyImage

        image = AutoImage(Image.open(BytesIO(png_bytes)))
        image.set_size(width=_INLINE_IMAGE_WIDTH, height=_INLINE_IMAGE_HEIGHT)

        draw_kwargs: dict[str, Any] = {}
        if isinstance(image, KittyImage):
            draw_kwargs["method"] = "whole"
            draw_kwargs["compress"] = 1

        image.draw(**draw_kwargs)
        image.close()
        return True
    except Exception:
        return False


def _render_plotext(
    labels: list[str],
    values: list[float],
    label_col: str,
    value_col: str,
    *,
    show_header: bool = True,
) -> None:
    display_labels = [_short_label(label) for label in labels]

    plt.clear_figure()
    plt.theme("dark")
    plt.plot_size(80, 22)
    plt.bar(display_labels, values)
    plt.title(f"{value_col} by {label_col}")
    plt.xlabel(label_col)
    plt.ylabel(value_col)

    if show_header:
        console.print()
        console.print(f"[bright_blue]Chart:[/bright_blue] {value_col} by {label_col}")
    plt.show()
    console.print()


def _render_matplotlib_file(
    labels: list[str],
    values: list[float],
    label_col: str,
    value_col: str,
    *,
    open_viewer: bool,
    save_dir: str | None,
) -> None:
    figure, pyplot = _build_bar_chart_figure(labels, values, label_col, value_col)
    png_bytes = _figure_to_png_bytes(figure, pyplot, dpi=_FILE_DPI)
    path = _write_png_file(png_bytes, save_dir)

    console.print()
    console.print(f"[bright_blue]Chart saved:[/bright_blue] {path}")
    if open_viewer:
        _try_open_chart(path)
    console.print()


def _write_png_file(png_bytes: bytes, save_dir: str | None) -> Path:
    charts_dir = Path(save_dir) if save_dir else Path.cwd() / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = charts_dir / f"promptsql_{timestamp}.png"
    path.write_bytes(png_bytes)
    return path


def _try_open_chart(path: Path) -> None:
    try:
        if sys.platform == "darwin":
            subprocess.Popen(
                ["open", str(path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif sys.platform == "win32":
            subprocess.Popen(
                ["start", "", str(path)],
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            subprocess.Popen(
                ["xdg-open", str(path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    except OSError:
        console.print(
            "[dim]Could not open chart automatically — open the PNG path above.[/dim]"
        )
