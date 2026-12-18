import time

from django.core.cache import caches


CACHE_ALIAS = "whatsapp_rate_limit"
MAX_REQUESTS = 600


def check_flow_rate_limit():
    """
    Initial global request limit.

    Uses a Redis-backed Django cache with atomic
    add/incr operations. Does not store request data.
    """

    cache = caches[CACHE_ALIAS]

    minute = int(time.time() // 60)
    key = f"flow:global:{minute}"

    try:
        created = cache.add(
            key,
            1,
            timeout=120,
        )

        if created:
            count = 1
        else:
            count = cache.incr(key)

    except Exception:
        return False, 503

    if count > MAX_REQUESTS:
        return False, 429

    return True, 200
