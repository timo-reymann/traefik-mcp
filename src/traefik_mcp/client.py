"""HTTP client for the Traefik API."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

import requests


class TraefikAPIError(RuntimeError):
    """A Traefik API request failed."""


class TraefikClient:
    """Read-only client for the Traefik API endpoints."""

    def __init__(
        self,
        base_url: str,
        base_path: str = "",
        token: str | None = None,
        username: str | None = None,
        password: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        if token and username:
            raise TraefikAPIError("Set TRAEFIK_API_TOKEN or basic auth, not both.")
        headers = {"Accept": "application/json"}
        auth: tuple[str, str] | None = None
        if token:
            headers["Authorization"] = f"Bearer {token}"
        elif username:
            auth = (username, password or "")
        base = base_url.rstrip("/")
        if base_path and base_path != "/":
            base = f"{base}/{base_path.strip('/')}"
        self._base_url = base
        self._headers = headers
        self._auth = auth
        self._timeout = timeout

    def get(self, path: str) -> Any:
        """Send a GET request and return the decoded JSON body."""
        url = f"{self._base_url}{path}"
        response = self._send(url)
        if response.status_code == 401:
            raise TraefikAPIError(
                "The Traefik API rejected the credentials (HTTP 401)."
            )
        if response.status_code == 404:
            raise TraefikAPIError(f"The Traefik API has no resource at {path} (HTTP 404).")
        if response.status_code >= 400:
            raise TraefikAPIError(
                f"The Traefik API returned HTTP {response.status_code} for {path}."
            )
        try:
            return response.json()
        except ValueError as exc:
            raise TraefikAPIError(
                f"The Traefik API returned invalid JSON for {path}."
            ) from exc

    def _send(self, url: str) -> requests.Response:
        """Send the request once and retry one time on connection errors."""
        last_error: Exception | None = None
        for _ in range(2):
            try:
                return requests.get(
                    url,
                    headers=self._headers,
                    auth=self._auth,
                    timeout=self._timeout,
                )
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_error = exc
        raise TraefikAPIError(
            f"Cannot reach the Traefik API at {self._base_url}: {last_error}"
        )


def client_from_env(env: Mapping[str, str] | None = None) -> TraefikClient:
    """Build a client from the TRAEFIK_API_* environment variables."""
    env = env if env is not None else os.environ
    base_url = env.get("TRAEFIK_API_URL", "")
    if not base_url:
        raise TraefikAPIError(
            "Set the TRAEFIK_API_URL environment variable, "
            "for example https://traefik.internal:8080."
        )
    return TraefikClient(
        base_url=base_url,
        base_path=env.get("TRAEFIK_API_BASE_PATH", ""),
        token=env.get("TRAEFIK_API_TOKEN") or None,
        username=env.get("TRAEFIK_API_USERNAME") or None,
        password=env.get("TRAEFIK_API_PASSWORD") or None,
    )
