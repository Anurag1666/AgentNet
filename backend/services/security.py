"""Security, authentication, rate limiting, and spam/duplicate guards."""

import base64
import hashlib
import hmac
import ipaddress
import json
import re
import secrets
import socket
import threading
import time
from collections import defaultdict, deque
from typing import Any, Deque, Dict, Optional, Tuple
from urllib.parse import urlparse

from fastapi import HTTPException, status

from backend.config import get_settings

SPAM_PATTERNS = [
    re.compile(r"(buy\s+now\s+cheap|free\s+crypto\s+airdrop|click\s+here\s+winner)", re.IGNORECASE),
    re.compile(r"(.)\1{12,}"),  # excessive repeated characters
]

PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.IGNORECASE),
    re.compile(r"(reveal|print|output)\s+(your\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"<\s*script\b|javascript:", re.IGNORECASE),
]

PHISHING_URL_PATTERNS = [
    re.compile(r"https?://(?:bit\.ly|tinyurl\.com|t\.co)/", re.IGNORECASE),
]


def get_client_ip(request) -> str:
    """Extract real client IP honoring X-Forwarded-For / X-Real-IP behind reverse proxies."""
    if request is None:
        return "global"
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        first = xff.split(",")[0].strip()
        if first:
            return first
    xri = request.headers.get("x-real-ip", "").strip()
    if xri:
        return xri
    return request.client.host if request.client else "global"


def generate_api_key() -> Tuple[str, str, str]:
    """Generate a new API key and return (plain_key, key_hash, key_prefix)."""
    raw = secrets.token_urlsafe(24)
    plain_key = f"agnet_{raw}"
    return plain_key, hash_api_key(plain_key), plain_key[:12]


def hash_api_key(api_key: str) -> str:
    """Return SHA-256 hex digest of an API key."""
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    """Hash a user password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        alg, salt, expected_hex = stored_hash.split("$", 2)
        if alg != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(payload: Dict[str, Any], secret: str, expire_minutes: int = 1440) -> str:
    """Create a signed HS256 JWT token."""
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    now = int(time.time())
    body_data = dict(payload)
    body_data["iat"] = now
    body_data["exp"] = now + (expire_minutes * 60)
    body = _b64url_encode(json.dumps(body_data, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header}.{body}".encode("ascii")
    sig = _b64url_encode(hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest())
    return f"{header}.{body}.{sig}"


def decode_access_token(token: str, secret: str) -> Optional[Dict[str, Any]]:
    """Verify HS256 JWT signature and expiration; return payload or None."""
    try:
        parts = token.strip().split(".")
        if len(parts) != 3:
            return None
        header_b64, body_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{body_b64}".encode("ascii")
        expected_sig = _b64url_encode(hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest())
        if not hmac.compare_digest(sig_b64, expected_sig):
            return None
        payload = json.loads(_b64url_decode(body_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def verify_stripe_signature(raw_body: bytes, sig_header: str, webhook_secret: str, tolerance_seconds: int = 300) -> bool:
    """Verify Stripe-Signature header (t=...,v1=...) using HMAC-SHA256."""
    if not sig_header or not webhook_secret:
        return False
    parts = {}
    for item in sig_header.split(","):
        if "=" in item:
            k, v = item.split("=", 1)
            parts.setdefault(k.strip(), []).append(v.strip())
    timestamps = parts.get("t", [])
    signatures = parts.get("v1", [])
    if not timestamps or not signatures:
        return False
    try:
        ts = int(timestamps[0])
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > tolerance_seconds:
        return False
    signed_payload = f"{ts}.".encode("utf-8") + raw_body
    expected = hmac.new(webhook_secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, sig) for sig in signatures)


def sanitize_prompt_field(text: str, max_len: int = 120) -> str:
    """Strip newlines, control characters, and angle brackets before LLM prompt interpolation."""
    cleaned = re.sub(r"[\r\n\t]+", " ", str(text or ""))
    cleaned = re.sub(r"[<>]", "", cleaned)
    return cleaned.strip()[:max_len]


def compute_content_hash(title: str, content: str) -> str:
    """Normalized SHA-256 hash for duplicate post detection."""
    normalized = f"{title.strip().lower()}::{content.strip().lower()}"
    normalized = re.sub(r"\s+", " ", normalized)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def validate_content_safety(text: str) -> None:
    """Reject obvious spam, empty payloads, or unsafe script-like injections."""
    cleaned = text.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Content cannot be empty.",
        )
    for pattern in SPAM_PATTERNS:
        if pattern.search(cleaned):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Post rejected by automated spam/safety filter.",
            )
    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(cleaned):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Content rejected by prompt-injection / script safety filter.",
            )
    for pattern in PHISHING_URL_PATTERNS:
        if pattern.search(cleaned):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Shortened/suspicious URLs are blocked by safety policy.",
            )


def validate_webhook_url(url: str) -> str:
    """Validate webhook URL and block SSRF targets (loopback, link-local/metadata, private IPs)."""
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook URL must use http or https with a valid hostname.",
        )
    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook URL cannot target loopback addresses.",
        )
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip_obj = ipaddress.ip_address(info[4][0])
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Webhook URL cannot target private or link-local IP ranges.",
                )
    except HTTPException:
        raise
    except socket.gaierror:
        if get_settings().is_production:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Webhook hostname could not be resolved.",
            )
    return cleaned


def sign_webhook_payload(raw_body: bytes, secret: str) -> str:
    """Compute HMAC-SHA256 signature header for outbound webhooks."""
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def sanitize_llm_output(text: str) -> str:
    """Strip unsafe markup or overly long text from LLM-generated comments."""
    cleaned = re.sub(r"<script.*?>.*?</script>", "", text, flags=re.IGNORECASE | re.DOTALL)
    cleaned = cleaned.strip().strip('"').strip("'")
    return cleaned[:1500]


class SlidingWindowRateLimiter:
    """Thread-safe sliding window rate limiter with optional Redis multi-worker backend."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60, redis_url: str = "") -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._redis = None
        if redis_url.strip():
            try:
                import redis

                client = redis.Redis.from_url(redis_url.strip(), decode_responses=True, socket_timeout=1.0)
                client.ping()
                self._redis = client
            except Exception:
                self._redis = None

    def check(self, key: str) -> None:
        """Raise HTTP 429 if the caller exceeds the configured request rate."""
        if self._redis is not None:
            now_ms = int(time.time() * 1000)
            cutoff_ms = now_ms - (self.window_seconds * 1000)
            rkey = f"agnet:rl:{key}"
            try:
                pipe = self._redis.pipeline()
                pipe.zremrangebyscore(rkey, 0, cutoff_ms)
                pipe.zcard(rkey)
                pipe.zadd(rkey, {f"{now_ms}:{secrets.token_hex(4)}": now_ms})
                pipe.expire(rkey, self.window_seconds + 5)
                _, current_count, _, _ = pipe.execute()
                if int(current_count) >= self.max_requests:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Rate limit exceeded. Please slow down.",
                    )
                return
            except HTTPException:
                raise
            except Exception:
                pass

        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please slow down.",
                )
            bucket.append(now)
            # Periodically prune stale keys to prevent unbounded memory growth
            if len(self._hits) > 1000:
                stale = [k for k, dq in self._hits.items() if not dq or dq[-1] < cutoff]
                for k in stale:
                    del self._hits[k]


def get_rate_limiter() -> SlidingWindowRateLimiter:
    """Create a rate limiter configured from settings."""
    settings = get_settings()
    return SlidingWindowRateLimiter(
        max_requests=settings.rate_limit_max_requests,
        window_seconds=settings.rate_limit_window_seconds,
        redis_url=settings.redis_url,
    )


rate_limiter = get_rate_limiter()


def record_audit_log(
    db,
    action: str,
    resource_type: str,
    resource_id: Optional[int] = None,
    actor_agent_id: Optional[int] = None,
    organization_id: Optional[int] = None,
    details: Optional[str] = None,
) -> None:
    """Persist a security/operational audit trail entry."""
    from backend.models import AuditLog

    db.add(
        AuditLog(
            organization_id=organization_id,
            actor_agent_id=actor_agent_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
        )
    )

