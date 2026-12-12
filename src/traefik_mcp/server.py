"""MCP server with tools for the read-only Traefik API."""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Literal

from mcp import MCPError
from mcp.server.mcpserver import MCPServer

from .client import TraefikAPIError, TraefikClient, client_from_env

INSTRUCTIONS = (
    "Tools for a Traefik proxy instance through its read-only API. "
    "Use the version tool first to check the Traefik version. "
    "Routers, services and middlewares exist per protocol: http, tcp and udp "
    "for routers and services, http and tcp for middlewares."
)

server = MCPServer(
    "traefik-mcp",
    instructions=INSTRUCTIONS,
)


@lru_cache(maxsize=1)
def get_client() -> TraefikClient:
    try:
        return client_from_env()
    except TraefikAPIError as exc:
        raise MCPError(code=400, message=str(exc)) from exc


def _api_call(fn: Any, *args: Any, **kwargs: Any) -> Any:
    try:
        return fn(*args, **kwargs)
    except TraefikAPIError as exc:
        raise MCPError(code=400, message=str(exc)) from exc


def _get_resource(path: str, name: str | None) -> Any:
    if name is not None:
        return _api_call(get_client().get, f"{path}/{name}")
    return _api_call(get_client().get, path)


def _list_or_get(path: str, name: str | None, search: str | None) -> Any:
    if name is not None:
        return _get_resource(path, name)
    items = _api_call(get_client().get, path)
    if not search or not isinstance(items, list):
        return items
    needle = search.lower()
    return [item for item in items if needle in str(item).lower()]


@server.tool()
def traefik_version() -> dict[str, Any]:
    """Return the Traefik version and codename."""
    return _api_call(get_client().get, "/api/version")


@server.tool()
def traefik_overview() -> dict[str, Any]:
    """Return request totals, enabled features and active providers for HTTP, TCP and UDP."""
    return _api_call(get_client().get, "/api/overview")


@server.tool()
def traefik_entrypoints(name: str | None = None) -> Any:
    """List all entry points with their listen addresses, or return one entry point by name."""
    return _get_resource("/api/entrypoints", name)


@server.tool()
def traefik_routers(
    protocol: Literal["http", "tcp", "udp"] = "http",
    name: str | None = None,
    search: str | None = None,
) -> Any:
    """List routers for a protocol, or return one router by name. A router maps a rule to a service."""
    return _list_or_get(f"/api/{protocol}/routers", name, search)


@server.tool()
def traefik_services(
    protocol: Literal["http", "tcp", "udp"] = "http",
    name: str | None = None,
    search: str | None = None,
) -> Any:
    """List services for a protocol, or return one service by name. A service holds the backend servers."""
    return _list_or_get(f"/api/{protocol}/services", name, search)


@server.tool()
def traefik_middlewares(
    protocol: Literal["http", "tcp"] = "http",
    name: str | None = None,
    search: str | None = None,
) -> Any:
    """List middlewares for a protocol, or return one middleware by name."""
    return _list_or_get(f"/api/{protocol}/middlewares", name, search)


@server.tool()
def traefik_certificates() -> dict[str, Any]:
    """List TLS certificates, certificate stores and TLS options known to Traefik."""
    raw = _api_call(get_client().get, "/api/rawdata")
    tls = raw.get("tls", {}) if isinstance(raw, dict) else {}
    if not isinstance(tls, dict):
        tls = {}
    return {
        "certificates": tls.get("certificates", []),
        "stores": tls.get("stores", {}),
        "options": tls.get("options", {}),
    }


def main() -> None:
    """Start the MCP server on stdio."""
    try:
        get_client()
    except MCPError as exc:
        import sys

        print(f"traefik-mcp: {exc.error.message}", file=sys.stderr)
        raise SystemExit(1) from exc
    server.run()
