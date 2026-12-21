import time
from collections import defaultdict, deque
from threading import Lock
from fastapi import HTTPException

_BUCKETS = defaultdict(deque)
_LOCK = Lock()

def enforce_rate_limit(key: str, limit: int, window_sec: int) -> None:
    now = time.time()
    cutoff = now - window_sec
    with _LOCK:
        q = _BUCKETS[key]
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(status_code=429, detail="Too many requests. Please try again shortly.")
        q.append(now)
