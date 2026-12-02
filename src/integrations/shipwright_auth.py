"""Shipwright SaaS authentication (HS256 JWT) and signed webhook delivery."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

import httpx

from src.db.shipwright_credentials import (
    get_shipwright_credential,
    invalidate_shipwright_credentials_cache,
)

_DEFAULT_DEV_SECRET = "twinscan_shipwright_local_dev_secret"


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    pad = "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(segment + pad)


def get_shipwright_shared_secret(
    explicit_secret: Optional[str] = None,
    repo: Any = None,
) -> str:
    """Resolve the Shipwright HMAC shared secret (explicit -> Postgres -> app_settings -> env).

    Args:
        explicit_secret: Optional explicit secret override (bypassing Postgres/env lookup).
        repo: Optional TwinScan repository for pooled Postgres ``credentials`` and
            ``app_settings`` lookup.

    Returns:
        Configured shared secret string, or ``""`` when unconfigured (local dev mode).
    """
    if explicit_secret is not None:
        return str(explicit_secret).strip()
    resolved = get_shipwright_credential("twinscan", "sharedSecret", repo=repo)
    return str(resolved or "").strip()


def mint_shipwright_jwt(
    workspace_id: str,
    project_id: str,
    secret: str,
    *,
    actor: str = "shipwright_web",
    ttl_seconds: int = 300,
    now_ts: Optional[int] = None,
) -> str:
    """Mint a short-lived HS256 JWT scoping a Shipwright workspace and project.

    Args:
        workspace_id: Shipwright tenant workspace identifier.
        project_id: Hardware project identifier scoped for the request.
        secret: Shared HMAC-SHA256 signing secret.
        actor: Acting identity label embedded in the token.
        ttl_seconds: Token validity lifetime in seconds.
        now_ts: Optional UNIX timestamp override for deterministic testing.

    Returns:
        Compact ``header.payload.signature`` HS256 JWT string.
    """
    signing_key = str(secret or "").strip() or _DEFAULT_DEV_SECRET
    issued_at = int(time.time()) if now_ts is None else int(now_ts)
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": "shipwright",
        "workspace_id": str(workspace_id),
        "project_id": str(project_id),
        "actor": str(actor or "shipwright_web"),
        "iat": issued_at,
        "exp": issued_at + max(1, int(ttl_seconds)),
    }
    encoded_header = _b64url_encode(json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    encoded_payload = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signing_input = f"{encoded_header}.{encoded_payload}".encode("ascii")
    sig = hmac.new(signing_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{encoded_header}.{encoded_payload}.{_b64url_encode(sig)}"


def verify_shipwright_jwt(
    auth_header: Optional[str],
    secret: Optional[str] = None,
    *,
    now_ts: Optional[int] = None,
    repo: Any = None,
) -> Dict[str, Any]:
    """Verify a Bearer HS256 JWT from Shipwright, or allow local dev mode when unconfigured.

    When verification fails against a cached secret (e.g. after secret rotation in
    Shipwright's PostgreSQL ``credentials`` table), invalidates the credential cache once
    and retries before rejecting.

    Args:
        auth_header: Raw ``Authorization`` header value (``Bearer <token>``) or token string.
        secret: Optional explicit secret overriding Postgres/env lookup.
        now_ts: Optional UNIX timestamp override for expiry evaluation.
        repo: Optional TwinScan repository for pooled Postgres credential lookup.

    Returns:
        Decoded claims dictionary containing ``workspace_id``, ``project_id``, and ``actor``.

    Raises:
        ValueError: If a shared secret is active and the token is missing, malformed,
            has an invalid signature, or is expired.
    """
    configured_secret = get_shipwright_shared_secret(secret, repo=repo)
    raw = str(auth_header or "").strip()
    if raw.lower().startswith("bearer "):
        token = raw[7:].strip()
    else:
        token = raw

    if not token:
        if not configured_secret:
            return {"iss": "local_dev", "workspace_id": "local", "actor": "shipwright_dev", "verified": False}
        raise ValueError("Missing Bearer token for Shipwright integration.")

    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed JWT: expected 3 dot-separated segments.")

    header_b64, payload_b64, sig_b64 = parts
    try:
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        provided_sig = _b64url_decode(sig_b64)
    except Exception as exc:
        raise ValueError(f"Unable to decode JWT segments: {exc}") from exc

    if header.get("alg") != "HS256":
        raise ValueError("Unsupported JWT algorithm: expected HS256.")

    signing_key = configured_secret or _DEFAULT_DEV_SECRET
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(signing_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        retried_ok = False
        if secret is None:
            invalidate_shipwright_credentials_cache()
            refreshed_secret = get_shipwright_shared_secret(None, repo=repo)
            refreshed_key = refreshed_secret or _DEFAULT_DEV_SECRET
            if refreshed_key != signing_key:
                refreshed_sig = hmac.new(refreshed_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
                retried_ok = hmac.compare_digest(provided_sig, refreshed_sig)
        if not retried_ok:
            raise ValueError("Invalid Shipwright JWT signature.")

    current_ts = int(time.time()) if now_ts is None else int(now_ts)
    exp = int(payload.get("exp") or 0)
    if exp <= current_ts:
        raise ValueError("Shipwright JWT has expired.")

    return {**payload, "verified": True}


def extract_verified_workspace_id(
    auth_header: Optional[str],
    *,
    repo: Any = None,
    required: bool = False,
) -> Tuple[Optional[str], Dict[str, Any]]:
    """Verify an optional or required Shipwright Bearer JWT and extract ``workspace_id``.

    Args:
        auth_header: Raw ``Authorization`` header value.
        repo: Optional TwinScan repository for pooled Postgres credential lookup.
        required: When ``True``, always enforces ``verify_shipwright_jwt`` (for
            ``/api/integrations/shipwright/*``). When ``False``, only verifies when
            an ``Authorization`` header is supplied (for ``/api/microbit/projects*``).

    Returns:
        Tuple of ``(workspace_id, claims)`` where ``workspace_id`` is ``None`` for
        unauthenticated local studio calls and a non-empty tenant ID when a verified
        JWT is present.

    Raises:
        ValueError: When a required or supplied JWT is missing, invalid, or expired.
    """
    raw = str(auth_header or "").strip()
    if not required and not raw:
        return None, {"iss": "local_dev", "workspace_id": "local", "actor": "local_studio", "verified": False}
    claims = verify_shipwright_jwt(raw, repo=repo)
    if claims.get("verified"):
        ws = str(claims.get("workspace_id") or "").strip()
        return (ws or None), claims
    return None, claims


def project_belongs_to_workspace(
    project: Dict[str, Any],
    workspace_id: Optional[str],
) -> bool:
    """Return whether ``project`` is accessible to the verified ``workspace_id``.

    Args:
        project: Persisted hardware project dictionary.
        workspace_id: Verified tenant workspace ID, or ``None`` for local dev mode.

    Returns:
        ``True`` when local mode is active or the project belongs to ``workspace_id``.
    """
    if workspace_id is None:
        return True
    clean_ws = str(workspace_id).strip()
    if not clean_ws:
        return True
    proj_ws = str(project.get("workspace_id") or "").strip()
    if clean_ws in {"default", "local"}:
        return proj_ws in {"", "default", "local"}
    return proj_ws == clean_ws


def sign_shipwright_webhook(body_bytes: bytes, secret: str) -> str:
    """Compute an HMAC-SHA256 webhook signature header value (``sha256=<hex>``).

    Args:
        body_bytes: Exact serialized UTF-8 webhook payload bytes.
        secret: Shared HMAC secret.

    Returns:
        Formatted ``sha256=<hexdigest>`` signature header string.
    """
    key = (str(secret or "").strip() or _DEFAULT_DEV_SECRET).encode("utf-8")
    digest = hmac.new(key, body_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def deliver_shipwright_webhook(
    callback_url: str,
    event_type: str,
    payload: Dict[str, Any],
    *,
    secret: str = "",
    max_retries: int = 3,
    timeout_s: float = 10.0,
    sleep_fn: Any = time.sleep,
) -> Dict[str, Any]:
    """Deliver a signed JSON webhook event to Shipwright with retry-on-failure policy.

    Args:
        callback_url: Destination ``http://`` or ``https://`` callback URL.
        event_type: Webhook event type header (``X-Shipwright-Event``).
        payload: JSON-serializable event body.
        secret: Optional HMAC signing secret for ``X-Shipwright-Signature``.
        max_retries: Maximum delivery attempts (defaults to 3).
        timeout_s: Per-request HTTP timeout in seconds.
        sleep_fn: Sleep callable for retry backoff injection in tests.

    Returns:
        Delivery status dict including ``ok``, ``attempts``, ``status_code``, and ``signature``.
    """
    parsed = urlparse(str(callback_url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        err = f"Invalid webhook callback_url (expected http/https): {callback_url!r}"
        sys.stderr.write(f"[shipwright.webhook] {err}\n")
        return {"ok": False, "attempts": 0, "status_code": 0, "error": err}

    body_dict = {
        "event": str(event_type),
        "timestamp": int(time.time()),
        "data": payload,
    }
    body_bytes = json.dumps(body_dict, separators=(",", ":"), sort_keys=True).encode("utf-8")
    sig = sign_shipwright_webhook(body_bytes, secret)
    headers = {
        "Content-Type": "application/json",
        "X-Shipwright-Event": str(event_type),
        "X-Shipwright-Signature": sig,
    }

    attempts = max(1, int(max_retries))
    last_err = ""
    last_status = 0
    for idx in range(attempts):
        try:
            resp = httpx.post(callback_url, content=body_bytes, headers=headers, timeout=timeout_s)
            last_status = int(resp.status_code)
            if 200 <= last_status < 300:
                return {
                    "ok": True,
                    "attempts": idx + 1,
                    "status_code": last_status,
                    "signature": sig,
                }
            last_err = f"HTTP {last_status}: {resp.text[:200]}"
            sys.stderr.write(f"[shipwright.webhook] Attempt {idx + 1}/{attempts} failed: {last_err}\n")
        except Exception as exc:
            last_err = str(exc)
            sys.stderr.write(f"[shipwright.webhook] Attempt {idx + 1}/{attempts} exception: {last_err}\n")
        if idx < attempts - 1:
            sleep_fn(0.3 * (3**idx))

    return {
        "ok": False,
        "attempts": attempts,
        "status_code": last_status,
        "signature": sig,
        "error": last_err,
    }
