"""Smoke tests for the seed environment."""

import requests


def test_dependencies_import():
    import mcp

    assert mcp is not None
    assert requests.__version__


def test_placeholder():
    # Replace with real tests as the server grows.
    assert True
