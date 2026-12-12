"""Tests for the Traefik API client."""

from __future__ import annotations

from unittest.mock import patch

import pytest
import requests

from traefik_mcp.client import TraefikAPIError, TraefikClient, client_from_env

RESPONSES: dict[str, dict] = {
    "/api/version": {"Version": "v3.8.0", "Codename": "beaufort"},
    "/api/entrypoints": [{"name": "web", "address": ":80"}],
}


def _fake_response(status: int, body: dict | list | str):
    from unittest.mock import MagicMock

    response = MagicMock()
    response.status_code = status
    if isinstance(body, (dict, list)):
        response.json.return_value = body
    else:
        response.json.side_effect = ValueError(body)
    return response


def _get(path: str, client: TraefikClient):
    with patch("traefik_mcp.client.requests.get") as get:
        get.return_value = _fake_response(200, RESPONSES[path])
        return get, client.get(path)


def test_get_returns_json():
    _, body = _get("/api/version", TraefikClient("https://traefik:8080"))
    assert body["Version"] == "v3.8.0"


def test_base_path_is_appended():
    get, _ = _get("/api/version", TraefikClient("https://traefik", base_path="/traefik/"))
    url = get.call_args.args[0]
    assert url == "https://traefik/traefik/api/version"


def test_bearer_token_header():
    get, _ = _get("/api/version", TraefikClient("https://traefik", token="secret"))
    headers = get.call_args.kwargs["headers"]
    assert headers["Authorization"] == "Bearer secret"


def test_basic_auth():
    get, _ = _get("/api/version", TraefikClient("https://traefik", username="u", password="p"))
    assert get.call_args.kwargs["auth"] == ("u", "p")


def test_token_and_username_conflict():
    with pytest.raises(TraefikAPIError):
        TraefikClient("https://traefik", token="t", username="u")


def test_retry_on_connection_error():
    with patch("traefik_mcp.client.requests.get") as get:
        get.side_effect = requests.ConnectionError("down")
        with pytest.raises(TraefikAPIError, match="Cannot reach"):
            TraefikClient("https://traefik").get("/api/version")
    assert get.call_count == 2


def test_unauthorized_maps_to_error():
    with patch("traefik_mcp.client.requests.get") as get:
        get.return_value = _fake_response(401, {})
        with pytest.raises(TraefikAPIError, match="401"):
            TraefikClient("https://traefik").get("/api/version")


def test_not_found_maps_to_error():
    with patch("traefik_mcp.client.requests.get") as get:
        get.return_value = _fake_response(404, {})
        with pytest.raises(TraefikAPIError, match="404"):
            TraefikClient("https://traefik").get("/api/entrypoints/missing")


def test_invalid_json_maps_to_error():
    with patch("traefik_mcp.client.requests.get") as get:
        get.return_value = _fake_response(200, "<html>")
        with pytest.raises(TraefikAPIError, match="invalid JSON"):
            TraefikClient("https://traefik").get("/api/version")


def test_client_from_env_requires_url():
    with pytest.raises(TraefikAPIError, match="TRAEFIK_API_URL"):
        client_from_env(env={})


def test_client_from_env_reads_values():
    client = client_from_env(
        env={
            "TRAEFIK_API_URL": "https://traefik:8080/",
            "TRAEFIK_API_BASE_PATH": "/api",
            "TRAEFIK_API_TOKEN": "abc",
        }
    )
    assert client._base_url == "https://traefik:8080/api"
    assert client._headers["Authorization"] == "Bearer abc"
