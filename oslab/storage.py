"""Disk-head movement for a fixed queue of cylinder requests."""


POLICIES = ("FCFS", "SSTF", "LOOK")


def simulate(requests: tuple[int, ...], head: int, direction: str, policy: str) -> dict:
    if policy not in POLICIES:
        raise ValueError(f"Unknown disk policy: {policy}")

    if policy == "LOOK":
        at_head = [cylinder for cylinder in requests if cylinder == head]
        lower = sorted((cylinder for cylinder in requests if cylinder < head), reverse=True)
        higher = sorted(cylinder for cylinder in requests if cylinder > head)
        order = at_head + (higher + lower if direction == "up" else lower + higher)
    elif policy == "SSTF":
        pending = list(requests)
        order = []
        cursor = head
        while pending:
            index = min(range(len(pending)), key=lambda index: abs(pending[index] - cursor))
            cursor = pending.pop(index)
            order.append(cursor)
    else:
        order = requests

    trace = []
    total = 0
    cursor = head
    for step, cylinder in enumerate(order, start=1):
        movement = abs(cylinder - cursor)
        total += movement
        trace.append({"step": step, "from": cursor, "to": cylinder, "movement": movement, "total": total})
        cursor = cylinder
    return {
        "summary": {"algorithm": policy, "requests": len(requests), "movement": total,
                    "avg_movement": total / len(requests)},
        "trace": trace,
    }
