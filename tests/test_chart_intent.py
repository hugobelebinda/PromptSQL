"""Tests for chart intent detection."""

from src.chart_intent import wants_chart


def test_wants_chart_detects_graph():
    assert wants_chart("show me a graph of revenue by category")


def test_wants_chart_detects_chart():
    assert wants_chart("chart total units by status")


def test_wants_chart_detects_plot():
    assert wants_chart("plot sales by region")


def test_wants_chart_false_for_plain_query():
    assert not wants_chart("top 5 users by total spending")


def test_wants_chart_false_for_empty():
    assert not wants_chart("")
