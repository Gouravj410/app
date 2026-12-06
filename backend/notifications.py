"""Shared notification service: one dispatcher, separate per-provider token formats and senders."""

import asyncio
import json
import logging
import os
import re
from urllib.parse import urlparse

from pywebpush import WebPushException, webpush

logger = logging.getLogger(__name__)

# platform -> providers allowed for it; tokens are never interchangeable across providers.
PLATFORM_PROVIDERS = {"web": {"webpush"}, "android": {"fcm"}}
ALL_PROVIDERS = ("webpush", "fcm")
FCM_TOKEN_RE = re.compile(r"^[A-Za-z0-9_:\-]{100,4096}$")
FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"

_fcm_session = None


def provider_ready(provider: str) -> bool:
    if provider == "webpush":
        return all(os.environ.get(k) for k in ("VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY", "VAPID_SUBJECT"))
    if provider == "fcm":
        return bool(os.environ.get("FCM_SERVICE_ACCOUNT_JSON"))
    return False


def ready_providers() -> list[str]:
    return [p for p in ALL_PROVIDERS if provider_ready(p)]


def validate_token(platform: str, provider: str, token: str) -> str:
    """Return the normalised token for this provider, or raise ValueError."""
    if provider not in PLATFORM_PROVIDERS.get(platform, set()):
        raise ValueError(f"Provider '{provider}' is not valid for platform '{platform}'")
    if provider == "webpush":
        try:
            sub = json.loads(token)
        except ValueError:
            raise ValueError("Web push token must be a PushSubscription JSON string")
        if not isinstance(sub, dict):
            raise ValueError("Web push token must be a PushSubscription JSON object")
        endpoint = sub.get("endpoint") or ""
        keys = sub.get("keys") or {}
        if urlparse(endpoint).scheme != "https" or not keys.get("p256dh") or not keys.get("auth"):
            raise ValueError("Web push subscription needs an https endpoint and p256dh/auth keys")
        return json.dumps({"endpoint": endpoint, "keys": {"p256dh": keys["p256dh"], "auth": keys["auth"]}},
                          separators=(",", ":"))
    if not FCM_TOKEN_RE.match(token):
        raise ValueError("FCM registration token format is invalid")
    return token


def token_hint(provider: str, token: str) -> str:
    if provider == "webpush":
        return urlparse(json.loads(token)["endpoint"]).netloc
    return f"…{token[-8:]}"


def _result(status: str, http_status=None, error=None, deactivate=False) -> dict:
    return {"status": status, "http_status": http_status, "error": error, "deactivate": deactivate}


def _send_webpush(token: str, payload: dict) -> dict:
    try:
        resp = webpush(
            subscription_info=json.loads(token),
            data=json.dumps(payload),
            vapid_private_key=os.environ["VAPID_PRIVATE_KEY"],
            vapid_claims={"sub": os.environ["VAPID_SUBJECT"]},
            ttl=300,
            timeout=10,
        )
        return _result("ACCEPTED", resp.status_code)
    except WebPushException as exc:
        code = exc.response.status_code if exc.response is not None else None
        return _result("FAILED", code, str(exc)[:300], code in (404, 410))
    except Exception as exc:  # network / crypto errors are recorded, never hidden
        return _result("FAILED", None, f"{type(exc).__name__}: {exc}"[:300])


def _send_fcm(token: str, payload: dict) -> dict:
    global _fcm_session
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account

    try:
        info = json.loads(os.environ["FCM_SERVICE_ACCOUNT_JSON"])
        if _fcm_session is None:
            creds = service_account.Credentials.from_service_account_info(info, scopes=[FCM_SCOPE])
            _fcm_session = AuthorizedSession(creds)
        body = {"message": {
            "token": token,
            "notification": {"title": payload["title"], "body": payload["body"]},
            "data": {k: str(v) for k, v in payload.items()},
            "android": {"priority": "high"},
        }}
        r = _fcm_session.post(f"https://fcm.googleapis.com/v1/projects/{info['project_id']}/messages:send",
                              json=body, timeout=10)
        if r.status_code == 200:
            return _result("ACCEPTED", 200)
        return _result("FAILED", r.status_code, r.text[:300], r.status_code == 404 or "UNREGISTERED" in r.text)
    except Exception as exc:
        return _result("FAILED", None, f"{type(exc).__name__}: {exc}"[:300])


async def send(device: dict, payload: dict) -> dict:
    """Send to one device. ACCEPTED means the provider accepted it (not a delivery receipt)."""
    provider = device["provider"]
    if not provider_ready(provider):
        return _result("NOT_CONFIGURED", error=f"{provider} credentials are not configured on the server")
    sender = _send_webpush if provider == "webpush" else _send_fcm
    result = await asyncio.to_thread(sender, device["token"], payload)
    if result["status"] != "ACCEPTED":
        logger.warning("push %s to device %s: %s", provider, device["id"], result["error"])
    return result
