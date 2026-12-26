import math
import threading
import time
import uuid

from django.core.cache import cache


LOCK_SECONDS = 210
SUCCESS_SECONDS = 30
UNKNOWN_SECONDS = 120

_mutex = threading.Lock()


def cache_key(user_id):
    return f"virtual-tryon:{user_id}"


def remaining(user_id):
    state = cache.get(cache_key(user_id))

    if not state:
        return 0

    if not isinstance(state, dict):
        return 120

    return max(
        0,
        math.ceil(state["until"] - time.time()),
    )


def acquire(user_id):
    token = uuid.uuid4().hex

    state = {
        "token": token,
        "until": time.time() + LOCK_SECONDS,
    }

    with _mutex:
        if cache.add(
            cache_key(user_id),
            state,
            timeout=LOCK_SECONDS,
        ):
            return token

    return None


def finish(user_id, token, seconds):
    key = cache_key(user_id)

    with _mutex:
        state = cache.get(key)

        if not isinstance(state, dict):
            return

        if state.get("token") != token:
            return

        if seconds <= 0:
            cache.delete(key)
            return

        cache.set(
            key,
            {
                "token": token,
                "until": time.time() + seconds,
            },
            timeout=seconds,
        )
