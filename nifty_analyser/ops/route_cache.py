"""Keep a route's answer until a data file changes, the day turns over, or 19:00 IST passes (F-501).
At 19:00 a day without prices starts to count as missed (features/calendar.sessions_behind)."""
import functools
import os
from datetime import date, datetime
from zoneinfo import ZoneInfo


def _evening() -> bool:
    return datetime.now(ZoneInfo("Asia/Kolkata")).hour >= 19


def _signature(dirs) -> tuple:
    out, todo = [], [str(d) for d in dirs]
    while todo:
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    if e.is_dir(follow_symlinks=False):
                        todo.append(e.path)
                    else:
                        s = e.stat()
                        out.append((e.path, s.st_mtime_ns, s.st_size))
        except FileNotFoundError:
            continue
    return tuple(sorted(out))


def cached(method):
    """For methods of objects with `processed` and `raw` directories. Errors are not kept. Do not mutate the answer."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        store = self.__dict__.setdefault("_route_cache", {})
        key = (method.__name__, args, tuple(sorted(kwargs.items())))
        stamp = (date.today(), _evening(), _signature((self.processed, self.raw)))
        hit = store.get(key)
        if hit and hit[0] == stamp:
            return hit[1]
        out = method(self, *args, **kwargs)
        if len(store) >= 16:
            store.clear()
        store[key] = (stamp, out)
        return out
    return wrapper
