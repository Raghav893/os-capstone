"""Load and validate the shared JSON workload before running simulations."""

import json
from dataclasses import dataclass
from pathlib import Path

from .deadlock import Snapshot
from .scheduling import Process


@dataclass(frozen=True)
class Workload:
    name: str
    processes: tuple[Process, ...]
    quantum: int
    references: tuple[int, ...]
    frames: int
    snapshots: tuple[Snapshot, ...]
    cylinders: int
    head: int
    direction: str
    disk_requests: tuple[int, ...]


def object_at(value, field: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{field} must be an object")
    return value


def name_at(value, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > 60:
        raise ValueError(f"{field} must be a printable name of 1 to 60 characters")
    return value.strip()


def integer_at(value, field: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{field} must be an integer from {low} to {high}")
    return value


def list_at(value, field: str, low: int, high: int) -> list:
    if not isinstance(value, list) or not low <= len(value) <= high:
        length = str(low) if low == high else f"{low} to {high}"
        raise ValueError(f"{field} must be an array with {length} entries")
    return value


def names_at(value, field: str, limit: int) -> tuple[str, ...]:
    names = tuple(name_at(name, f"{field}[{index}]") for index, name in enumerate(list_at(value, field, 1, limit)))
    if len(set(names)) != len(names):
        raise ValueError(f"{field} must contain unique names")
    return names


def numbers_at(value, field: str, min_count: int, max_count: int, high: int) -> tuple[int, ...]:
    return tuple(integer_at(number, f"{field}[{index}]", 0, high)
                 for index, number in enumerate(list_at(value, field, min_count, max_count)))


def parse_snapshot(value, field: str) -> Snapshot:
    value = object_at(value, field)
    name = name_at(value.get("name"), f"{field}.name")
    processes = names_at(value.get("processes"), f"{field}.processes", 100)
    resources = names_at(value.get("resources"), f"{field}.resources", 20)
    width = len(resources)
    available = numbers_at(value.get("available"), f"{field}.available", width, width, 1_000_000)
    matrices = {}
    for key in ("allocation", "maximum", "request"):
        rows = list_at(value.get(key), f"{field}.{key}", len(processes), len(processes))
        matrices[key] = tuple(numbers_at(row, f"{field}.{key}[{index}]", width, width, 1_000_000)
                              for index, row in enumerate(rows))

    allocation, maximum, request = (matrices[key] for key in ("allocation", "maximum", "request"))
    totals = [free + sum(row[column] for row in allocation) for column, free in enumerate(available)]
    for process, held, claim, wanted in zip(processes, allocation, maximum, request):
        for resource, a, m, r, total in zip(resources, held, claim, wanted, totals):
            if not a + r <= m <= total:
                raise ValueError(f"{field} ({process}, {resource}) requires allocation + request <= maximum <= total")

    return Snapshot(name, processes, resources, available, allocation, maximum, request)


def load(path: Path) -> Workload:
    with path.open(encoding="utf-8-sig") as source:
        data = object_at(json.load(source), "workload")

    name = name_at(data.get("name"), "name")
    cpu = object_at(data.get("cpu"), "cpu")
    quantum = integer_at(cpu.get("quantum"), "cpu.quantum", 1, 1_000_000)
    processes = []
    for index, process_data in enumerate(list_at(cpu.get("processes"), "cpu.processes", 1, 200)):
        field = f"cpu.processes[{index}]"
        row = object_at(process_data, field)
        processes.append(Process(name_at(row.get("id"), f"{field}.id"),
                                 integer_at(row.get("arrival"), f"{field}.arrival", 0, 1_000_000),
                                 integer_at(row.get("burst"), f"{field}.burst", 1, 1_000_000)))
    if len({process.pid for process in processes}) != len(processes):
        raise ValueError("cpu.processes must contain unique IDs")
    if sum((process.burst + quantum - 1) // quantum for process in processes) > 20_000:
        raise ValueError("cpu workload would exceed 20,000 Round Robin slices; increase the quantum or reduce bursts")

    memory = object_at(data.get("memory"), "memory")
    frames = integer_at(memory.get("frames"), "memory.frames", 1, 128)
    references = numbers_at(memory.get("references"), "memory.references", 1, 5_000, 1_000_000)

    snapshots = tuple(parse_snapshot(snapshot, f"deadlock[{index}]") for index, snapshot in
                      enumerate(list_at(data.get("deadlock"), "deadlock", 1, 20)))
    if len({snapshot.name for snapshot in snapshots}) != len(snapshots):
        raise ValueError("deadlock snapshots must contain unique names")

    disk = object_at(data.get("disk"), "disk")
    cylinders = integer_at(disk.get("cylinders"), "disk.cylinders", 1, 1_000_000)
    head = integer_at(disk.get("head"), "disk.head", 0, cylinders - 1)
    direction = disk.get("direction")
    if direction not in ("up", "down"):
        raise ValueError("disk.direction must be 'up' or 'down'")
    requests = numbers_at(disk.get("requests"), "disk.requests", 1, 2_000, cylinders - 1)

    return Workload(name, tuple(processes), quantum, references, frames, snapshots,
                    cylinders, head, direction, requests)
