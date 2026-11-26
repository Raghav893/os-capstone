"""Banker's safety test and multi-instance detection on the same snapshot."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Snapshot:
    name: str
    processes: tuple[str, ...]
    resources: tuple[str, ...]
    available: tuple[int, ...]
    allocation: tuple[tuple[int, ...], ...]
    maximum: tuple[tuple[int, ...], ...]
    request: tuple[tuple[int, ...], ...]


def reduce_snapshot(snapshot: Snapshot, demands: tuple[tuple[int, ...], ...], detection: bool) -> dict:
    work = list(snapshot.available)
    pending = []
    excluded = []
    for index, allocation in enumerate(snapshot.allocation):
        if detection and not any(allocation):
            excluded.append(snapshot.processes[index])
        else:
            pending.append(index)

    sequence = []
    steps = []
    while pending:
        progressed = False
        for index in pending[:]:
            if all(demand <= free for demand, free in zip(demands[index], work)):
                before = work.copy()
                work = [free + held for free, held in zip(work, snapshot.allocation[index])]
                process = snapshot.processes[index]
                sequence.append(process)
                steps.append({"process": process, "before": before, "demand": demands[index], "after": work.copy()})
                pending.remove(index)
                progressed = True
        if not progressed:
            break

    return {
        "sequence": sequence,
        "unresolved": [snapshot.processes[index] for index in pending],
        "excluded": excluded,
        "steps": steps,
        "final_work": work,
    }


def analyze(snapshot: Snapshot) -> dict:
    need = tuple(
        tuple(claim - held for claim, held in zip(maximum, allocation))
        for maximum, allocation in zip(snapshot.maximum, snapshot.allocation)
    )
    safety = reduce_snapshot(snapshot, need, detection=False)
    detection = reduce_snapshot(snapshot, snapshot.request, detection=True)
    return {
        "summary": {
            "scenario": snapshot.name,
            "banker_safe": not safety["unresolved"],
            "deadlocked_count": len(detection["unresolved"]),
            "deadlocked_processes": ", ".join(detection["unresolved"]) or "None",
        },
        "resources": snapshot.resources,
        "available": snapshot.available,
        "safety": safety,
        "detection": detection,
    }
