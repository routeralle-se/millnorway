"""Client for Mill's cloud API."""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Iterator
from typing import Any
from urllib.parse import quote

from .sense import Sense

BASE_URL = "https://api.millnorwaycloud.com/"
USER_AGENT = "millnorway-python"


class MillError(Exception):
    """A request to Mill failed. `status` is the HTTP status, if there was one."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class MillAuthError(MillError):
    """Mill rejected the login."""


class MillRateLimitError(MillError):
    """Mill is receiving too many requests; wait before trying again."""


class MillClient:
    """Read-only client. Signs in on first use and renews its token when it expires."""

    def __init__(
        self, username: str, password: str, *, timeout: float = 15, base_url: str = BASE_URL
    ) -> None:
        self._username = username
        self._password = password
        self._timeout = timeout
        self._base_url = base_url.rstrip("/") + "/"
        self._token: str | None = None
        self._refresh_token: str | None = None

    def sense_devices(self) -> list[Sense]:
        """Fetch every Mill Sense on the account with its latest readings."""
        # Mill files the Sense under the device family "Sensors".
        return [
            Sense.from_api(device, house, room)
            for house, room, device in self._devices()
            if ((device.get("deviceType") or {}).get("parentType") or {}).get("name") == "Sensors"
        ]

    def _devices(self) -> Iterator[tuple[str | None, str | None, dict[str, Any]]]:
        houses = self._get("houses") or {}
        for house in (houses.get("ownHouses") or []) + (houses.get("sharedHouses") or []):
            if not house.get("id"):
                continue
            path = f"houses/{quote(str(house['id']), safe='')}/devices"
            for room in self._get(path) or []:
                if isinstance(room, dict):
                    room_name = room.get("roomName") or room.get("name")
                    for device in room.get("devices") or []:
                        yield house.get("name"), room_name, device
            for device in (self._get(f"{path}/independent") or {}).get("items") or []:
                yield house.get("name"), None, device

    def _get(self, path: str) -> Any:
        if not self._token:
            self._sign_in()
        try:
            return self._request("GET", path, self._token)
        except MillError as err:
            if err.status != 401:
                raise
        self._renew()
        return self._request("GET", path, self._token)

    def _sign_in(self) -> None:
        body = {"login": self._username, "password": self._password}
        try:
            tokens = self._request("POST", "customer/auth/sign-in", body=body)
        except MillError as err:
            if err.status in (400, 401, 403):
                raise MillAuthError(str(err), err.status) from None
            raise
        self._store(tokens)

    def _renew(self) -> None:
        if self._refresh_token:
            try:
                self._store(self._request("POST", "customer/auth/refresh", self._refresh_token))
                return
            except MillError as err:
                if err.status != 401:
                    raise
        self._sign_in()

    def _store(self, tokens: Any) -> None:
        if not isinstance(tokens, dict) or not tokens.get("idToken"):
            raise MillError("Mill's sign-in response contained no token")
        self._token = tokens["idToken"]
        self._refresh_token = tokens.get("refreshToken")

    def _request(
        self, method: str, path: str, token: str | None = None, body: Any = None
    ) -> Any:
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        data = None
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        request = urllib.request.Request(
            self._base_url + path, data=data, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as err:
            detail = err.read(300).decode(errors="replace")
            kind = MillRateLimitError if err.code == 429 else MillError
            raise kind(f"{method} {path}: HTTP {err.code} {detail}", err.code) from None
        except (OSError, http.client.HTTPException, ValueError) as err:
            raise MillError(f"{method} {path}: {err}") from err
