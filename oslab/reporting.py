"""Run the requested modules and publish readable and machine-readable evidence."""

import csv
import json
import tempfile
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from . import deadlock, memory, scheduling, storage
from .workload import Workload


LABELS = {"cpu": "CPU scheduling", "memory": "Page replacement",
          "deadlock": "Deadlock analysis", "disk": "Disk scheduling"}

COLUMNS = {
    "cpu": (("algorithm", "Policy"), ("avg_wait", "Avg wait"), ("avg_turnaround", "Avg turnaround"),
            ("avg_response", "Avg response"), ("utilization_pct", "Utilization %")),
    "memory": (("algorithm", "Policy"), ("references", "References"), ("hits", "Hits"), ("faults", "Faults"),
               ("fault_pct", "Fault %")),
    "deadlock": (("scenario", "Snapshot"), ("banker_safe", "Banker safe"),
                 ("deadlocked_count", "Deadlock count"), ("deadlocked_processes", "Deadlocked")),
    "disk": (("algorithm", "Policy"), ("requests", "Requests"), ("movement", "Total movement"),
             ("avg_movement", "Avg movement")),
}


def calculate(workload: Workload, module: str) -> list[dict]:
    if module == "cpu":
        return [scheduling.simulate(workload.processes, workload.quantum, policy) for policy in scheduling.POLICIES]
    if module == "memory":
        return [memory.simulate(workload.references, workload.frames, policy) for policy in memory.POLICIES]
    if module == "deadlock":
        return [deadlock.analyze(snapshot) for snapshot in workload.snapshots]
    if module == "disk":
        return [storage.simulate(workload.disk_requests, workload.head, workload.direction, policy)
                for policy in storage.POLICIES]
    raise ValueError(f"Unknown module: {module}")


def display(value) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return f"{value:.2f}"
    if value is None:
        return "-"
    return str(value)


def table(headers, rows) -> str:
    text_rows = [list(headers)] + [[display(value) for value in row] for row in rows]
    widths = [max(len(cell) for cell in column) for column in zip(*text_rows)]
    lines = ["  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip() for row in text_rows]
    lines.insert(1, "  ".join("-" * width for width in widths))
    return "\n".join(lines)


def comparison(workload: Workload, module: str, results: list[dict]) -> str:
    contexts = {
        "cpu": f"{len(workload.processes)} processes | RR quantum {workload.quantum} | time in ticks",
        "memory": f"{workload.frames} frames | {len(workload.references)} references",
        "deadlock": f"{len(workload.snapshots)} snapshots | maximum claims and current requests",
        "disk": f"Head {workload.head} | LOOK {workload.direction} | movement in cylinders",
    }
    columns = COLUMNS[module]
    rows = [[result["summary"][key] for key, _ in columns] for result in results]
    summary_table = table([label for _, label in columns], rows)
    return f"{LABELS[module]}\n{contexts[module]}\n\n{summary_table}"


def trace_text(workload: Workload, results_by_module: dict[str, list[dict]]) -> str:
    sections = [f"RESOURCE LAB / {workload.name}"]
    for module, results in results_by_module.items():
        sections.append(comparison(workload, module, results))
        for result in results:
            if module == "cpu":
                sections.append(f"{result['summary']['algorithm']} / CPU slices\n" + table(
                    ("Start", "End", "Process"),
                    ((row["start"], row["end"], row["process"] if row["process"] is not None else "[idle]")
                     for row in result["timeline"])))
                sections.append(table(("Process", "Arrival", "Burst", "Completion", "Waiting", "Turnaround", "Response"),
                                      (row.values() for row in result["process_metrics"])))
            elif module == "memory":
                sections.append(f"{result['summary']['algorithm']} / Frame trace\n" + table(
                    ("Step", "Page", "Result", "Evicted", "Frames"),
                    ((row["step"], row["page"], "Hit" if row["hit"] else "Fault", row["evicted"], row["frames"])
                     for row in result["trace"])))
            elif module == "deadlock":
                sections.append(f"{result['summary']['scenario']} / Resources {', '.join(result['resources'])}"
                                f" / Available {list(result['available'])}")
                for key, label in (("safety", "Banker safety"), ("detection", "Deadlock detection")):
                    run = result[key]
                    details = [
                        f"Sequence: {', '.join(run['sequence']) or '-'}",
                        f"Unresolved: {', '.join(run['unresolved']) or '-'}",
                        f"Excluded (zero allocation): {', '.join(run['excluded']) or '-'}",
                        f"Final work: {run['final_work']}",
                    ]
                    if run["steps"]:
                        details.append(table(("Process", "Work before", "Demand", "Work after"),
                                             (row.values() for row in run["steps"])))
                    sections.append(label + "\n" + "\n".join(details))
            else:
                sections.append(f"{result['summary']['algorithm']} / Head trace\n" + table(
                    ("Step", "From", "To", "Movement", "Total"), (row.values() for row in result["trace"])))
    return "\n\n".join(sections) + "\n"


def publish(output: Path, workload: Workload, results: dict[str, list[dict]]) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    destination = output / f"run-{uuid4().hex[:12]}"
    with tempfile.TemporaryDirectory(prefix=".pending-", dir=output) as temporary:
        staged = Path(temporary) / "report"
        staged.mkdir()
        with (staged / "summary.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["workload", "module", "algorithm_or_scenario", "metric", "value"])
            for module, records in results.items():
                for result in records:
                    record = result["summary"]
                    title_key = "scenario" if module == "deadlock" else "algorithm"
                    for metric, value in record.items():
                        if metric != title_key:
                            writer.writerow([workload.name, module, record[title_key], metric, value])
        with (staged / "traces.json").open("w", encoding="utf-8") as stream:
            json.dump({"workload": asdict(workload), "results": results}, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        (staged / "traces.txt").write_text(trace_text(workload, results), encoding="utf-8")
        staged.rename(destination)
    return destination
