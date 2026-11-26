"""Single-core CPU scheduling with arrival times and zero context-switch cost."""

from collections import deque
from dataclasses import dataclass
from statistics import fmean


@dataclass(frozen=True)
class Process:
    pid: str
    arrival: int
    burst: int


POLICIES = ("FCFS", "SJF", "RR")


def simulate(processes: tuple[Process, ...], quantum: int, policy: str) -> dict:
    if policy not in POLICIES:
        raise ValueError(f"Unknown CPU policy: {policy}")
    if policy == "RR" and quantum < 1:
        raise ValueError("Round Robin requires a positive quantum")

    incoming = deque(sorted(processes, key=lambda process: process.arrival))
    ready = deque()
    remaining = {process.pid: process.burst for process in processes}
    first_start = {}
    completed = {}
    timeline = []
    time = 0

    while incoming or ready:
        if not ready and incoming[0].arrival > time:
            next_arrival = incoming[0].arrival
            timeline.append({"start": time, "end": next_arrival, "process": None})
            time = next_arrival
        while incoming and incoming[0].arrival <= time:
            ready.append(incoming.popleft())

        if policy == "SJF":
            process = min(ready, key=lambda candidate: candidate.burst)
            ready.remove(process)
        else:
            process = ready.popleft()

        first_start.setdefault(process.pid, time)
        duration = remaining[process.pid]
        if policy == "RR":
            duration = min(duration, quantum)
        timeline.append({"start": time, "end": time + duration, "process": process.pid})
        time += duration
        remaining[process.pid] -= duration

        # Arrivals through the slice boundary join before the preempted process.
        while incoming and incoming[0].arrival <= time:
            ready.append(incoming.popleft())
        if remaining[process.pid]:
            ready.append(process)
        else:
            completed[process.pid] = time

    metrics = []
    for process in processes:
        turnaround = completed[process.pid] - process.arrival
        metrics.append({
            "process": process.pid,
            "arrival": process.arrival,
            "burst": process.burst,
            "completion": completed[process.pid],
            "waiting": turnaround - process.burst,
            "turnaround": turnaround,
            "response": first_start[process.pid] - process.arrival,
        })

    return {
        "summary": {
            "algorithm": policy,
            "avg_wait": fmean(row["waiting"] for row in metrics),
            "avg_turnaround": fmean(row["turnaround"] for row in metrics),
            "avg_response": fmean(row["response"] for row in metrics),
            "utilization_pct": 100 * sum(process.burst for process in processes) / time,
        },
        "timeline": timeline,
        "process_metrics": metrics,
    }
