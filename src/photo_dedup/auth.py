"""MSAL device-code flow authentication with token cache."""

from __future__ import annotations

import os
from pathlib import Path

import msal

from .config import AUTHORITY, SCOPES, TOKEN_CACHE_DIR, TOKEN_CACHE_FILE


def _cache_path() -> Path:
    d = Path(os.path.expanduser(TOKEN_CACHE_DIR))
    d.mkdir(parents=True, exist_ok=True)
    return d / TOKEN_CACHE_FILE


def _load_cache() -> msal.SerializableTokenCache:
    cache = msal.SerializableTokenCache()
    path = _cache_path()
    if path.exists():
        cache.deserialize(path.read_text())
    return cache


def _save_cache(cache: msal.SerializableTokenCache) -> None:
    if cache.has_state_changed:
        _cache_path().write_text(cache.serialize())


def clear_token_cache() -> None:
    """Delete the token cache file (logout)."""
    path = _cache_path()
    if path.exists():
        path.unlink()


def get_access_token(client_id: str) -> str:
    """Authenticate and return a valid access token.

    Uses cached token if available, otherwise initiates device-code flow.
    """
    cache = _load_cache()
    app = msal.PublicClientApplication(
        client_id,
        authority=AUTHORITY,
        token_cache=cache,
    )

    # Try silent token acquisition first
    accounts = app.get_accounts()
    if accounts:
        result = app.acquire_token_silent(SCOPES, account=accounts[0])
        if result and "access_token" in result:
            _save_cache(cache)
            return result["access_token"]

    # Fall back to device-code flow
    flow = app.initiate_device_flow(scopes=SCOPES)
    if "user_code" not in flow:
        raise RuntimeError(f"Device flow initiation failed: {flow.get('error_description', 'unknown error')}")

    print(f"\nTo sign in, visit: {flow['verification_uri']}")
    print(f"Enter code: {flow['user_code']}\n")

    result = app.acquire_token_by_device_flow(flow)
    if "access_token" not in result:
        raise RuntimeError(f"Authentication failed: {result.get('error_description', 'unknown error')}")

    _save_cache(cache)
    return result["access_token"]
