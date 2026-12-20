"""Single-process, bounded failure windows. The client IP comes from the ASGI server."""
from collections import OrderedDict, deque
from threading import Lock
from time import monotonic
from fastapi import HTTPException
from ..auth import digest

failures = OrderedDict()
guard = Lock()
WINDOW = 300


def attempt(request,email,operation):
    addr = request.client.host if request.client else "unknown"
    return [(digest(operation+":"+addr+":"+email.strip().lower()),8),
            (digest(operation+":"+addr),80)]


def throttle(keys, outcome="check"):
    now = monotonic()
    with guard:
        for key,limit in keys:
            times = failures.pop(key,deque(maxlen=limit))
            while times and times[0]<=now-WINDOW:
                times.popleft()
            if outcome=="failed":
                times.append(now)
            if times and not (outcome=="success" and key==keys[0][0]):
                failures[key]=times
            if outcome=="check" and len(times)>=limit:
                raise HTTPException(429,"Too many attempts. Try again later.",
                                    headers={"Retry-After":str(max(1,int(WINDOW-(now-times[0]))+1))})
        while len(failures)>4096:
            failures.popitem(last=False)
