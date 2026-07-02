"""Tests for chart rendering."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from src.ui import visualizer


def test_matplotlib_chart_saved_when_requested(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    mock_fig = MagicMock()

    with patch(
        "src.ui.visualizer._build_bar_chart_figure",
        return_value=(mock_fig, MagicMock()),
    ), patch(
        "src.ui.visualizer._figure_to_png_bytes",
        return_value=b"png-bytes",
    ):
        visualizer.render_chart(
            ["region", "count"],
            [("Western", 10.0), ("Eastern", 20.0)],
            want_chart=True,
            display="file",
            open_viewer=True,
        )

    assert list(Path("charts").glob("promptsql_*.png"))
    assert "Chart saved:" in capsys.readouterr().out


def test_ascii_mode_uses_plotext(capsys):
    visualizer.render_chart(
        ["status", "total"],
        [("active", 1.0), ("inactive", 2.0)],
        display="ascii",
    )
    captured = capsys.readouterr()
    assert "Chart:" in captured.out


def test_inline_mode_draws_png_in_terminal(capsys):
    with patch("src.ui.visualizer._graphics_inline_available", return_value=True), patch(
        "src.ui.visualizer._build_bar_chart_figure",
        return_value=(MagicMock(), MagicMock()),
    ), patch(
        "src.ui.visualizer._figure_to_png_bytes",
        return_value=b"png-bytes",
    ), patch("src.ui.visualizer._draw_png_inline", return_value=True) as draw_inline:
        visualizer.render_chart(
            ["id", "status", "region", "total_spent"],
            [
                (56123, "inactive", "Southern", 203488.33),
                (19586, "active", "Northern", 197486.46),
            ],
            want_chart=True,
            display="inline",
        )

    draw_inline.assert_called_once()
    captured = capsys.readouterr()
    assert "Chart:" in captured.out
    assert "Chart saved:" not in captured.out


def test_inline_falls_back_to_ascii_on_block_terminals(capsys):
    with patch("src.ui.visualizer._graphics_inline_available", return_value=False):
        visualizer.render_chart(
            ["status", "total"],
            [("active", 1.0), ("inactive", 2.0)],
            display="inline",
        )

    captured = capsys.readouterr()
    assert "Chart:" in captured.out


def test_graph_keyword_skips_when_no_numeric_column(capsys):
    visualizer.render_chart(
        ["a", "b", "c"],
        [("x", "y", "z")],
        want_chart=True,
        display="ascii",
    )
    captured = capsys.readouterr()
    assert "Chart skipped" in captured.out
