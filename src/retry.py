import time
import logging
from functools import wraps
from typing import Callable, TypeVar

F = TypeVar("F", bound=Callable)
log = logging.getLogger(__name__)


def retry(times: int = 3, delay: float = 2.0):
    def decorator(fn: F) -> F:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return fn(*args, **kwargs)
                except Exception as e:
                    if attempt == times:
                        raise
                    wait = delay * attempt
                    log.warning(f"{fn.__name__} attempt {attempt}/{times} failed: {e} — retry in {wait:.0f}s")
                    time.sleep(wait)
        return wrapper  # type: ignore
    return decorator
