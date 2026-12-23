"""API client for OmaOomi (api.omaoomi.fi); auth in auth.py, see OMAOOMI_API.md."""
from __future__ import annotations

from datetime import date
import logging
import time
from typing import Any

import aiohttp

from .auth import (
    CannotConnect,
    InvalidAuth,
    async_get_customer_number,
    async_keycloak_login,
    async_refresh_tokens,
)
from .const import CONSUMPTION_RANGE_URL, CUSTOMER_URL

_LOGGER = logging.getLogger(__name__)

TOKEN_EXPIRY_MARGIN = 60.0
APP_HEADERS = {"Accept": "application/json", "x-app-platform": "web", "x-app-version": "web"}
DAY_PARAMS = {"includeCostsByType": "true", "skipFirstAndLastAvailable": "true",
              "isLastAvailableFullDay": "true"}


def parse_contracts(data: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Map GSRN -> {"id", "label"} for active electricity contracts.

    The contract ``id`` (not the GSRN) identifies the time series in API paths.
    """
    contracts: dict[str, dict[str, str]] = {}
    for contract in data.get("contracts") or []:
        point = contract.get("meteringPoint") or {}
        gsrn = point.get("gsrn")
        if not gsrn or not contract.get("isElectricityContract"):
            continue
        if not contract.get("isActive") or contract.get("endDate"):
            continue
        address = point.get("address") or {}
        street = " ".join(filter(None, (address.get("streetName"), address.get("buildingNumber"))))
        city = " ".join(filter(None, (address.get("postalCode"), address.get("city"))))
        label = ", ".join(filter(None, (street, city))) or gsrn
        contracts[str(gsrn)] = {"id": str(contract["id"]), "label": label}
    return contracts


class OmaOomiApiClient:
    """Client for the OmaOomi API (api.omaoomi.fi)."""

    def __init__(self, username: str, password: str, contract_id: str | None = None) -> None:
        self._username = username
        self._password = password
        self._contract_id = contract_id
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._token_expires: float = 0.0
        self._oomi_id: str | None = None
        self._session: aiohttp.ClientSession | None = None

    async def _ensure_session(self) -> aiohttp.ClientSession:
        """Create the aiohttp session once."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        """Close the aiohttp session."""
        if self._session and not self._session.closed:
            await self._session.close()

    def _store_tokens(self, body: dict[str, Any]) -> None:
        """Store an OIDC token response and its local expiry time."""
        self._access_token = body["access_token"]
        self._refresh_token = body.get("refresh_token") or self._refresh_token
        self._token_expires = time.monotonic() + float(body.get("expires_in", 300)) - TOKEN_EXPIRY_MARGIN

    async def async_login(self) -> None:
        """Log in via the Keycloak authorization-code flow and resolve the customer id."""
        session = await self._ensure_session()
        self._store_tokens(await async_keycloak_login(session, self._username, self._password))
        self._oomi_id = await async_get_customer_number(session, self._access_token)

    async def _ensure_valid_token(self) -> None:
        """Refresh tokens ahead of expiry, preferring the refresh-token grant."""
        if self._access_token and time.monotonic() < self._token_expires:
            return
        if self._refresh_token:
            try:
                session = await self._ensure_session()
                self._store_tokens(await async_refresh_tokens(session, self._refresh_token))
                return
            except (InvalidAuth, CannotConnect) as err:
                _LOGGER.debug("Token refresh failed, retrying with login: %s", err)
        await self.async_login()

    async def _get(
        self, url: str, params: dict[str, Any] | None = None,
        tolerated_statuses: tuple[int, ...] = (),
    ) -> Any:
        """Authenticated GET; forces a token refresh once on auth rejection."""
        session = await self._ensure_session()
        for attempt in range(2):
            await self._ensure_valid_token()
            if self._oomi_id is None:
                raise CannotConnect("Customer id not resolved; log in first")
            headers = {**APP_HEADERS, "Authorization": f"Bearer {self._access_token}", "x-oomi-id": self._oomi_id}
            try:
                async with session.get(url, params=params, headers=headers) as resp:
                    if resp.status in (401, 403):
                        if attempt == 0:
                            self._access_token = None
                            continue
                        raise InvalidAuth("Authentication failed after retry")
                    if resp.status in tolerated_statuses:
                        return None
                    resp.raise_for_status()
                    return await resp.json(content_type=None)
            except InvalidAuth:
                raise
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                raise CannotConnect(f"Connection error: {err}") from err
        raise CannotConnect("Failed to fetch data after retry")

    async def async_get_metering_points(self) -> dict[str, dict[str, str]]:
        """Return active electricity contracts: GSRN -> {"id", "label"}."""
        return parse_contracts(await self._get(CUSTOMER_URL))

    async def async_get_hourly(
        self, start: date, end: date
    ) -> list[dict[str, Any]] | None:
        """Fetch hourly consumption between two dates (inclusive).

        Rows are normalized to {"ts": UTC ISO-8601, "v": kWh, "c": EUR}: ``sum``
        is the full-hour energy despite ``endTime`` = ``startTime`` + 45 min, and
        ``c`` is the hour's ``costWithVat`` (energy + basic-fee share; use
        ``costsByType.consumption`` for energy-only). Placeholders for unmeasured
        hours (zero ``sum``, no ``realizedPrice``) are dropped. None means no
        data for the range, which stops the backfill walk.
        """
        if not self._contract_id:
            raise CannotConnect("No contract selected")
        url = f"{CONSUMPTION_RANGE_URL}/{self._contract_id}/Sales/{start}/{end}/Day"
        data = await self._get(url, DAY_PARAMS, tolerated_statuses=(500,))
        if data is None:
            return None
        rows: list[dict[str, Any]] = []
        for item in data.get("items") or []:
            if item.get("sum") is None:
                continue
            if not item.get("sum") and item.get("realizedPrice") is None:
                continue
            rows.append({"ts": item["startTime"], "v": item["sum"], "c": item.get("costWithVat") or 0.0})
        return rows or None
