import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request, status

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding window rate limiter keyed by client IP and bucket."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please retry shortly.",
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce_api_rate_limit(request: Request) -> None:
    settings = get_settings()
    if settings.APP_ENV == "test":
        return
    ip = get_client_ip(request)
    rate_limiter.check(f"api:{ip}", settings.RATE_LIMIT_REQUESTS_PER_MINUTE)


def enforce_auth_rate_limit(request: Request) -> None:
    settings = get_settings()
    if settings.APP_ENV == "test":
        return
    ip = get_client_ip(request)
    rate_limiter.check(f"auth:{ip}", settings.AUTH_RATE_LIMIT_PER_MINUTE)
