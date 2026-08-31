"""Retry scheduling with exponential backoff."""


def backoff_delay(attempt, base=0.5, factor=2.0, cap=30.0):
    """Delay in seconds before retry number `attempt` (1-based).

    The delay is base * factor ** (attempt - 1), clamped to `cap`. Attempt 1
    therefore waits `base` seconds. Raises ValueError if attempt < 1.
    """
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    delay = base * (factor ** (attempt - 1))
    return min(delay, cap)


def should_retry(status, attempt, max_attempts=5):
    """Whether a request that returned HTTP `status` should be retried.

    Retries are allowed while `attempt` is strictly less than `max_attempts`.
    Retryable statuses are 408, 429, and any 5xx. Everything else, including
    501, is treated as permanent.
    """
    if attempt >= max_attempts:
        return False
    if status in (408, 429):
        return True
    if status == 501:
        return False
    return 500 <= status < 600


def parse_retry_after(value, now=0.0):
    """Interpret a Retry-After header value, returning a delay in seconds.

    A bare integer is a delay in seconds. Anything else returns None. A
    negative delay is clamped to 0. `now` is accepted for symmetry with the
    HTTP-date form, which this subset does not implement.
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        seconds = int(text)
    except ValueError:
        return None
    return max(0.0, float(seconds))
