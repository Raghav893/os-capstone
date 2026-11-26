"""Page replacement simulation with an initially empty frame array."""

from collections import defaultdict, deque
from math import inf


POLICIES = ("FIFO", "LRU", "OPT")


def simulate(references: tuple[int, ...], capacity: int, policy: str) -> dict:
    if policy not in POLICIES:
        raise ValueError(f"Unknown memory policy: {policy}")

    frames = []
    loaded_at = {}
    last_used = {}
    upcoming = defaultdict(deque)
    if policy == "OPT":
        for index, page in enumerate(references):
            upcoming[page].append(index)

    trace = []
    faults = 0
    for index, page in enumerate(references):
        if policy == "OPT":
            upcoming[page].popleft()
        hit = page in frames
        evicted = None
        if not hit:
            faults += 1
            if len(frames) < capacity:
                frames.append(page)
            else:
                if policy == "FIFO":
                    evicted = min(frames, key=loaded_at.__getitem__)
                elif policy == "LRU":
                    evicted = min(frames, key=last_used.__getitem__)
                else:
                    evicted = max(frames, key=lambda resident: upcoming[resident][0] if upcoming[resident] else inf)
                frames[frames.index(evicted)] = page
                del loaded_at[evicted]
                del last_used[evicted]
            loaded_at[page] = index
        last_used[page] = index
        trace.append({"step": index + 1, "page": page, "hit": hit, "evicted": evicted, "frames": frames.copy()})

    count = len(references)
    return {
        "summary": {"algorithm": policy, "references": count, "hits": count - faults,
                    "faults": faults, "fault_pct": 100 * faults / count},
        "trace": trace,
    }
