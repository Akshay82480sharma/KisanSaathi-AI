"""KisanSaathi-AI Zero-Leakage Security Module.

Implements header sanitization, secret masking, log filters, and zero-leakage assertions.
Guarantees that sensitive external credentials (Gnani, Gemini, Database) are never leaked
to client responses, response headers, or server logs.
"""

import logging
import re
import sys
import traceback
from typing import Any, Callable, Dict, List, Optional, Set

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

logger = logging.getLogger("kisansaathi.security")

# Universal redaction token conforming to challenger specifications
REDACTION_TOKEN: str = "***REDACTED***"

# Sensitive header names that MUST NEVER be emitted in client responses
BLOCKED_RESPONSE_HEADERS: Set[str] = {
    "x-api-key-id",
    "x-api-key",
    "x-goog-api-key",
    "authorization",
    "proxy-authorization",
    "set-cookie",
    "server",
    "x-powered-by",
    "cookie",
    "x-custom-auth",
    "x-auth-token",
}

# Permitted functional headers (all other custom headers containing auth/token/secret are stripped)
WHITELISTED_RESPONSE_HEADERS: Set[str] = {
    "x-transcript",
    "x-response-text",
    "x-cited-sources",
    "x-latency-e2e-ms",
    "x-conversation-id",
    "content-type",
    "content-length",
    "content-encoding",
    "access-control-allow-origin",
    "access-control-allow-credentials",
    "access-control-expose-headers",
    "access-control-allow-methods",
    "access-control-allow-headers",
    "x-content-type-options",
    "x-frame-options",
    "x-xss-protection",
    "referrer-policy",
    "date",
    "vary",
    "etag",
    "cache-control",
}

# Regex patterns for common API keys, tokens, and credentials
SECRET_REGEX_PATTERNS: List[re.Pattern] = [
    re.compile(r"AIzaSy[A-Za-z0-9_-]+"),                                      # Google Gemini API key (arbitrary length)
    re.compile(r"Bearer\s+[A-Za-z0-9_\-\.]{10,}", re.I),                     # Bearer tokens
    re.compile(r"(?:X-API-Key-ID|X-API-Key|X-Goog-Api-Key|X-Custom-Auth):\s*[A-Za-z0-9_\-]+", re.I),
    re.compile(r"password=([^&\s]+)", re.I),                                  # Database passwords in query strings
    re.compile(r"//([^:]+):([^@]+)@", re.I),                                  # Connection URI credentials
    re.compile(r"(?:secret|token|api[_-]?key)[_-][A-Za-z0-9_-]{4,}", re.I),  # Generic secret/token variables
    re.compile(r"sk-[A-Za-z0-9_-]{4,}", re.I),                                # Common sk- style API keys
]

# In-memory registry of active secrets
_ACTIVE_SECRETS: Set[str] = set()


def register_active_secret(secret: str) -> None:
    """Register an active secret string for global redaction and sanitization."""
    if secret:
        clean = secret.strip()
        if len(clean) >= 4:
            _ACTIVE_SECRETS.add(clean)
            if hasattr(ZeroLeakageLogFilter, "active_secrets") and isinstance(ZeroLeakageLogFilter.active_secrets, set):
                ZeroLeakageLogFilter.active_secrets.add(clean)
            if hasattr(HeaderSanitizationMiddleware, "active_secrets") and isinstance(HeaderSanitizationMiddleware.active_secrets, set):
                HeaderSanitizationMiddleware.active_secrets.add(clean)


def get_active_secrets() -> Set[str]:
    """Retrieve all active secrets currently registered, including settings if accessible."""
    secrets = set(_ACTIVE_SECRETS)
    try:
        from app.core.config import get_settings
        settings = get_settings()
        if hasattr(settings, "GNANI_API_KEY") and settings.GNANI_API_KEY:
            val = settings.GNANI_API_KEY.get_secret_value().strip()
            if len(val) >= 4:
                secrets.add(val)
        if hasattr(settings, "GEMINI_API_KEY") and settings.GEMINI_API_KEY:
            val = settings.GEMINI_API_KEY.get_secret_value().strip()
            if len(val) >= 4:
                secrets.add(val)
        if hasattr(settings, "DATABASE_URL") and settings.DATABASE_URL:
            raw_url = settings.DATABASE_URL.get_secret_value() if hasattr(settings.DATABASE_URL, "get_secret_value") else str(settings.DATABASE_URL)
            match = re.search(r":([^:@]+)@", raw_url)
            if match:
                db_pass = match.group(1).strip()
                if len(db_pass) >= 4:
                    secrets.add(db_pass)
    except Exception:
        pass
    return secrets


def mask_secret_string(value: str, prefix_len: int = 4, suffix_len: int = 4) -> str:
    """Safely masks a sensitive string, exposing only a short prefix and suffix."""
    val = value.strip()
    if not val:
        return "[EMPTY]"
    if len(val) <= (prefix_len + suffix_len):
        return "********"
    return f"{val[:prefix_len]}****{val[-suffix_len:]}"


def scrub_secrets(value: Any, extra_secrets: Optional[Set[str]] = None, mask: str = REDACTION_TOKEN) -> Any:
    """Recursively scrub secrets from text, dictionaries, lists, and tuples."""
    all_secrets: Set[str] = set()
    if hasattr(ZeroLeakageLogFilter, "active_secrets") and isinstance(ZeroLeakageLogFilter.active_secrets, set):
        all_secrets.update(ZeroLeakageLogFilter.active_secrets)
    if hasattr(HeaderSanitizationMiddleware, "active_secrets") and isinstance(HeaderSanitizationMiddleware.active_secrets, set):
        all_secrets.update(HeaderSanitizationMiddleware.active_secrets)
    all_secrets.update(get_active_secrets())
    if extra_secrets:
        all_secrets.update(extra_secrets)

    active_list = [s.strip() for s in all_secrets if s and len(s.strip()) >= 4]

    if isinstance(value, str):
        res = value
        for s in active_list:
            res = re.compile(re.escape(s), re.I).sub(mask, res)
        for p in SECRET_REGEX_PATTERNS:
            if "//" in p.pattern:
                res = p.sub(rf"//\1:{mask}@", res)
            elif "password=" in p.pattern:
                res = p.sub(rf"password={mask}", res)
            else:
                res = p.sub(mask, res)
        return res
    elif isinstance(value, dict):
        new_dict = {}
        for k, v in value.items():
            k_clean = scrub_secrets(k, extra_secrets, mask)
            if (
                isinstance(k, str)
                and any(
                    sub in k.lower()
                    for sub in (
                        "api_key",
                        "auth_key",
                        "provided_key",
                        "password",
                        "secret",
                        "token",
                        "credential",
                    )
                )
                and isinstance(v, str)
            ):
                new_dict[k_clean] = mask
            else:
                new_dict[k_clean] = scrub_secrets(v, extra_secrets, mask)
        return new_dict
    elif isinstance(value, list):
        return [scrub_secrets(item, extra_secrets, mask) for item in value]
    elif isinstance(value, tuple):
        return tuple(scrub_secrets(item, extra_secrets, mask) for item in value)
    elif isinstance(value, set):
        return {scrub_secrets(item, extra_secrets, mask) for item in value}
    return value


def sanitize_text(text: str, mask: str = REDACTION_TOKEN) -> str:
    """Sanitize string by replacing active secrets and secret regex matches with mask."""
    if not isinstance(text, str) or not text:
        return text
    return scrub_secrets(text, mask=mask)


def sanitize_payload(payload: Any, mask: str = REDACTION_TOKEN) -> Any:
    """Recursively sanitize dict, list, or string structures."""
    return scrub_secrets(payload, mask=mask)


class ZeroLeakageLogFilter(logging.Filter):
    """Logging filter that intercepts all log records emitted by the backend.

    Scrubs known active secrets, secret patterns, and exception tracebacks from the output.
    """

    active_secrets: Set[str] = set()

    def __init__(
        self,
        secrets_to_redact: Optional[List[str]] = None,
        mask: str = REDACTION_TOKEN,
    ) -> None:
        super().__init__()
        self._secrets: Set[str] = set()
        self.mask: str = mask
        if secrets_to_redact:
            for s in secrets_to_redact:
                self.register_secret(s)
        for s in ZeroLeakageLogFilter.active_secrets:
            self.register_secret(s)

    def register_secret(self, secret: str) -> None:
        """Register a secret string to scrub if long enough to avoid false positives."""
        clean = secret.strip()
        if len(clean) >= 4:
            self._secrets.add(clean)
            ZeroLeakageLogFilter.active_secrets.add(clean)
            register_active_secret(clean)

    def filter(self, record: logging.LogRecord) -> bool:
        """Scrub record message, arguments, and exception tracebacks."""
        # 1. Scrub record message
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)

        # 2. Scrub record args
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(self._redact(str(arg)) for arg in record.args)
            elif isinstance(record.args, dict):
                record.args = {k: self._redact(str(v)) for k, v in record.args.items()}

        # 3. Intercept and scrub exception tracebacks (exc_info and exc_text)
        if record.exc_info:
            if not record.exc_text:
                try:
                    if isinstance(record.exc_info, tuple):
                        formatted = "".join(traceback.format_exception(*record.exc_info))
                    elif isinstance(record.exc_info, BaseException):
                        formatted = "".join(traceback.format_exception(record.exc_info))
                    else:
                        formatted = "".join(traceback.format_exception(*sys.exc_info()))
                    record.exc_text = self._redact(formatted)
                except Exception:
                    record.exc_text = self._redact(str(record.exc_info))
            else:
                record.exc_text = self._redact(record.exc_text)
            record.exc_info = None
        elif record.exc_text:
            record.exc_text = self._redact(record.exc_text)

        # 4. Scrub stack_info if present
        if getattr(record, "stack_info", None):
            record.stack_info = self._redact(str(record.stack_info))

        return True

    def _redact(self, text: str) -> str:
        if not isinstance(text, str) or not text:
            return text

        active = set(self._secrets)
        if hasattr(ZeroLeakageLogFilter, "active_secrets") and isinstance(ZeroLeakageLogFilter.active_secrets, set):
            active.update(ZeroLeakageLogFilter.active_secrets)
        active.update(get_active_secrets())

        for secret in active:
            if secret:
                text = re.compile(re.escape(secret), re.I).sub(self.mask, text)
                if r"\u" in text.lower() and len(secret) >= 4:
                    pattern_str = "".join(rf"(?:{re.escape(c)}|\\u{ord(c):04x})" for c in secret)
                    text = re.compile(pattern_str, re.I).sub(self.mask, text)

        for pattern in SECRET_REGEX_PATTERNS:
            if "//" in pattern.pattern:
                text = pattern.sub(rf"//\1:{self.mask}@", text)
            elif "password=" in pattern.pattern:
                text = pattern.sub(rf"password={self.mask}", text)
            else:
                text = pattern.sub(self.mask, text)

        return text


class HeaderSanitizationMiddleware(BaseHTTPMiddleware):
    """ASGI Middleware that guarantees no sensitive external credentials or leaked
    headers are transmitted to the frontend client in HTTP responses.
    """

    active_secrets: Set[str] = set()

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    @classmethod
    def register_secret(cls, secret: str) -> None:
        clean = secret.strip()
        if len(clean) >= 4:
            cls.active_secrets.add(clean)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response: Response = await call_next(request)

        # 1. Strip prohibited or suspicious headers
        headers_to_remove = []
        for header_name in list(response.headers.keys()):
            h_lower = header_name.lower()
            if h_lower in BLOCKED_RESPONSE_HEADERS:
                headers_to_remove.append(header_name)
            elif h_lower not in WHITELISTED_RESPONSE_HEADERS:
                if any(bad in h_lower for bad in ("auth", "token", "secret", "credential", "api-key", "cookie")):
                    headers_to_remove.append(header_name)

        for header in headers_to_remove:
            del response.headers[header]

        # 2. Sanitize values of all remaining response headers
        active = self.active_secrets | get_active_secrets()
        if hasattr(ZeroLeakageLogFilter, "active_secrets") and isinstance(ZeroLeakageLogFilter.active_secrets, set):
            active.update(ZeroLeakageLogFilter.active_secrets)

        for header_name, header_val in list(response.headers.items()):
            sanitized_val = scrub_secrets(header_val, active)
            for s in active:
                if s and s in header_val:
                    sanitized_val = sanitized_val.replace(s, REDACTION_TOKEN)
            if sanitized_val != header_val:
                response.headers[header_name] = sanitized_val

        # 3. Add OWASP recommended security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        return response


def assert_zero_leakage(target: Any, registered_secrets: Optional[List[str]] = None) -> None:
    """Automated zero-leakage verification helper for tests and diagnostic assertions.

    Recursively and case-insensitively scans dictionaries, lists, strings, and HTTP response
    objects to ensure no secret strings or blocked headers exist.
    """
    secrets_set: Set[str] = set()
    if registered_secrets:
        for s in registered_secrets:
            if s and len(s.strip()) >= 4:
                secrets_set.add(s.strip().lower())
    for s in get_active_secrets():
        if s and len(s.strip()) >= 4:
            secrets_set.add(s.strip().lower())
    if hasattr(ZeroLeakageLogFilter, "active_secrets") and isinstance(ZeroLeakageLogFilter.active_secrets, set):
        for s in ZeroLeakageLogFilter.active_secrets:
            if s and len(s.strip()) >= 4:
                secrets_set.add(s.strip().lower())

    def _scan(node: Any, path: str = "root") -> None:
        if node is None:
            return

        if isinstance(node, str):
            node_lower = node.lower()
            for sec in secrets_set:
                if sec in node_lower:
                    raise AssertionError(
                        f"CRITICAL ZERO-LEAKAGE FAILURE: Secret detected at path '{path}'! Match: '{sec}'"
                    )
        elif isinstance(node, bytes):
            try:
                decoded = node.decode("utf-8", errors="replace")
                _scan(decoded, f"{path}.bytes")
            except Exception:
                pass
        elif isinstance(node, dict):
            for k, v in node.items():
                k_str = str(k)
                k_lower = k_str.lower()
                if k_lower in BLOCKED_RESPONSE_HEADERS:
                    raise AssertionError(
                        f"CRITICAL ZERO-LEAKAGE FAILURE: Prohibited header key '{k}' found at '{path}'!"
                    )
                for sec in secrets_set:
                    if sec in k_lower:
                        raise AssertionError(
                            f"CRITICAL ZERO-LEAKAGE FAILURE: Secret detected in dict key '{k}' at '{path}'!"
                        )
                _scan(v, f"{path}.{k_str}")
        elif isinstance(node, (list, tuple, set)):
            for idx, item in enumerate(node):
                _scan(item, f"{path}[{idx}]")
        else:
            # Handle HTTP Response objects (httpx.Response, starlette.responses.Response)
            if hasattr(node, "headers") and isinstance(node.headers, (dict, list, object)):
                _scan(dict(node.headers), f"{path}.headers")
            if hasattr(node, "text") and isinstance(node.text, str):
                _scan(node.text, f"{path}.text")
            elif hasattr(node, "body") and isinstance(node.body, bytes):
                try:
                    _scan(node.body.decode("utf-8", errors="replace"), f"{path}.body")
                except Exception:
                    pass
            elif hasattr(node, "model_dump") and callable(node.model_dump):
                _scan(node.model_dump(), f"{path}.model_dump")
            elif hasattr(node, "__dict__"):
                _scan(node.__dict__, f"{path}.__dict__")

    _scan(target)
