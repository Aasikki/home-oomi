"""Keycloak OIDC login for OmaOomi; endpoint details in OMAOOMI_API.md."""
from __future__ import annotations

import base64
import hashlib
import re
import secrets
from typing import Any

import aiohttp

from .const import (
    AUTHORIZATION_URL,
    CLIENT_ID,
    REDIRECT_URI,
    SCOPE,
    TOKEN_URL,
    USERINFO_URL,
)


class CannotConnect(Exception):
    """Error to indicate we cannot connect."""


class InvalidAuth(Exception):
    """Error to indicate there is invalid auth."""


def _pkce_pair() -> tuple[str, str]:
    """Return a PKCE S256 (code_verifier, code_challenge) pair."""
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


def _form_action(html: str) -> str | None:
    """Extract the login form action URL from a Keycloak login page."""
    forms = re.findall(r"<form[^>]*>", html)
    preferred = [f for f in forms if "kc-form-login" in f] or forms
    for form in preferred:
        match = re.search(r'action="([^"]+)"', form)
        if match:
            return match[1].replace("&amp;", "&")
    return None


def _auth_code(locations: list[str]) -> str | None:
    """Find the authorization code in the post-login redirect chain."""
    for location in locations:
        if "code=" in location and "error=" not in location:
            match = re.search(r"[?&]code=([^&]+)", location)
            if match:
                return match[1]
    return None


async def async_keycloak_login(
    session: aiohttp.ClientSession, username: str, password: str
) -> dict[str, Any]:
    """Run the web login flow and return the OIDC token response.

    Mirrors the SPA's PKCE S256 authorization-code grant. Direct grants
    (grant_type=password) are rejected by the Oomi Keycloak client.
    """
    verifier, challenge = _pkce_pair()
    try:
        async with session.get(
            AUTHORIZATION_URL,
            params={
                "client_id": CLIENT_ID,
                "redirect_uri": REDIRECT_URI,
                "response_type": "code",
                "scope": SCOPE,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            },
        ) as resp:
            html = await resp.text()
            if resp.status >= 400:
                raise CannotConnect(f"Keycloak auth page returned HTTP {resp.status}")

        action = _form_action(html)
        if action is None:
            raise CannotConnect("Could not find the Keycloak login form")

        async with session.post(
            action,
            data={"username": username, "password": password, "credentialId": ""},
        ) as resp:
            locations = [str(resp.url)]
            locations += [h.headers.get("Location", "") for h in resp.history]

        code = _auth_code(locations)
        if code is None:
            raise InvalidAuth("Invalid email or password")

        async with session.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": CLIENT_ID,
                "code": code,
                "redirect_uri": REDIRECT_URI,
                "code_verifier": verifier,
            },
        ) as resp:
            body = await resp.json(content_type=None)
            if resp.status == 400:
                raise CannotConnect(f"Code exchange failed: {body.get('error')}")
            resp.raise_for_status()
            return body
    except InvalidAuth:
        raise
    except aiohttp.ClientError as err:
        raise CannotConnect(f"Login request failed: {err}") from err
    except (TimeoutError, ValueError) as err:
        raise CannotConnect(f"Login request failed: {err}") from err


async def async_refresh_tokens(
    session: aiohttp.ClientSession, refresh_token: str
) -> dict[str, Any]:
    """Exchange a refresh token for a new OIDC token set."""
    try:
        async with session.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": CLIENT_ID,
                "refresh_token": refresh_token,
            },
        ) as resp:
            body = await resp.json(content_type=None)
            if resp.status == 400:
                raise InvalidAuth("Refresh token rejected")
            resp.raise_for_status()
            return body
    except InvalidAuth:
        raise
    except aiohttp.ClientError as err:
        raise CannotConnect(f"Token refresh failed: {err}") from err


async def async_get_customer_number(
    session: aiohttp.ClientSession, access_token: str
) -> str:
    """Resolve the x-oomi-id customer number via Keycloak userinfo.

    Not an access-token claim; userinfo accepts the bearer token alone.
    Multi-customer accounts default to the first customer, like the web app.
    """
    headers = {"Accept": "application/json", "Authorization": f"Bearer {access_token}"}
    try:
        async with session.get(USERINFO_URL, headers=headers) as resp:
            if resp.status in (401, 403):
                raise InvalidAuth("Access token rejected by userinfo endpoint")
            resp.raise_for_status()
            data = await resp.json(content_type=None)
    except InvalidAuth:
        raise
    except aiohttp.ClientError as err:
        raise CannotConnect(f"Userinfo request failed: {err}") from err

    customers = data.get("customers") or []
    if not customers or not customers[0].get("customerNumber"):
        raise CannotConnect("No Oomi customer number found on the account")
    return str(customers[0]["customerNumber"])
