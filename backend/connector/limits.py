"""A small rate limit.

Counted in Django's cache, which in production is each worker's own memory, so
the true ceiling is the limit times the number of workers. That is enough to
stop somebody hammering a sign-in; it is not meant as an exact quota.
"""

from django.core.cache import cache


def client_ip(request) -> str:
    # nginx sets X-Real-IP itself, over anything the caller sent.
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR") or ""


def limited(key: str, limit: int, seconds: int = 60) -> bool:
    """Whether this is one too many in the window."""
    key = f"connector:{key}"
    cache.add(key, 0, seconds)
    try:
        return cache.incr(key) > limit
    except ValueError:  # it expired in between
        return False
