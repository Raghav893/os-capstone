# Resource Lab

Resource Lab is a Python-and-Bash application for comparing operating-system resource-management policies. A shared JSON workload drives the interactive menu, batch runner, validation, activity logging, and report exports.

## Run the application

Use Python 3.10 or later and Bash. On Windows, open Git Bash in this directory. Python's standard library is sufficient for running the application and tests.

```bash
bash run.sh menu
bash run.sh demo --workload data/campus.json
bash run.sh demo --workload data/campus_4_frames.json --module memory
bash run.sh test
```

`bash run.sh` also opens the menu. Choose `1` through `4` to compare policies in one module, `5` to run all modules and export reports, `6` to load a JSON file, or `0` to exit. Custom paths are relative to the directory where you launched the application. Quote paths that contain spaces on the command line.

Set `PYTHON_BIN` to a Python executable if the launcher selects a different interpreter. The equivalent Python commands work in PowerShell from the project root.

```powershell
python -m oslab
python -m oslab --batch --workload data/campus.json
python -m unittest discover -s tests -v
```

## Modules and measurements

| Module | Policies or checks | Evidence |
| --- | --- | --- |
| CPU scheduling | First Come, First Served (FCFS), non-preemptive Shortest Job First (SJF), Round Robin (RR) | CPU timeline, per-job completion and delays, average wait, turnaround, response and utilization |
| Page replacement | First In, First Out (FIFO), Least Recently Used (LRU), Optimal (OPT) | Frame contents, evictions, hits, faults and fault percentage |
| Deadlock analysis | Banker's safety check using remaining claims, plus multi-instance detection using current requests | Safe sequence or unresolved claims, completion passes, available resources and deadlocked holders |
| Disk scheduling | FCFS, Shortest Seek Time First (SSTF), LOOK | Service order, each seek distance, total and average head movement |

### Simulation rules

- CPU time starts at tick `0`. A timeline row covers `[start, end)`. The model uses one core, one CPU burst per job and zero context-switch cost. Equal arrivals retain input order, and SJF ties retain ready-queue order. RR admits arrivals through the slice boundary before re-queuing the unfinished job.
- Frames start empty. FIFO tracks insertion order, LRU tracks the latest reference and OPT evicts the page with the farthest next reference. OPT uses the future trace as a benchmark. Ties between pages never referenced again use the earliest frame slot.
- In each resource snapshot, `Need = Maximum - Allocation`. The safety check can include a process holding zero resources. Detection considers holders when identifying deadlocked participants. The current-request model assumes a process whose request can be satisfied can eventually release its allocation.
- The disk queue is static. Duplicate requests are serviced individually. SSTF ties follow input order. LOOK services requests at the starting head first, then moves in the configured direction while there are requests ahead. Distance is the absolute difference between cylinder numbers.

## Workloads and validation

Copy `data/campus.json` and edit it to run a new experiment. The two included workloads hold the CPU, resource snapshots, disk queue and reference string constant while changing frame capacity.

| JSON section | Required data and limits |
| --- | --- |
| Root | Workload `name`, plus `cpu`, `memory`, `deadlock`, and `disk` |
| `cpu` | `quantum` from 1 to 1,000,000. Supply 1 to 200 `processes` with unique `id`, nonnegative `arrival` and positive `burst`. Arrival and burst are capped at 1,000,000. RR may use up to 20,000 slices. |
| `memory` | `frames` from 1 to 128 and 1 to 5,000 `references`. Page IDs are integers from 0 to 1,000,000. |
| `deadlock` | 1 to 20 named snapshots. Each contains 1 to 100 unique `processes`, 1 to 20 unique `resources`, an `available` vector and `allocation`, `maximum`, and `request` matrices. Matrix rows match processes and columns match resources. Each quantity is an integer from 0 to 1,000,000. Every cell satisfies `allocation + request <= maximum <= total`, where `total = available + sum(allocation)` for its resource. |
| `disk` | `cylinders` from 1 to 1,000,000, a `head`, `direction` set to `up` or `down`, and 1 to 2,000 `requests`. Head and requests are in `0` through `cylinders - 1`. |

Names use 1 to 60 printable characters. The application checks the full workload before running. Invalid inputs show a field-specific error. Invalid menu actions return to the menu with the last loaded workload. Batch errors use exit status 1.

## Read or reproduce the evidence

Batch runs and menu option `5` print comparisons and generate files under `runs/run-<id>/`. Use `--output <folder>` to change the parent directory. `activity.log` in that parent directory records workload loads, module runs, exports and errors.

| Export | Contents |
| --- | --- |
| `summary.csv` | One metric per row, identified by workload, module and policy or scenario |
| `traces.json` | Validated inputs, metrics and step-by-step data for every selected policy |
| `traces.txt` | Human-readable comparisons, timelines, frame tables, resource passes and disk movements |

Saved runs are in `evidence/3-frames/` and `evidence/4-frames/`. `evidence/test_results.txt` contains the test run. `evidence/screenshots/` contains captures of rendered console transcripts from the Bash launcher.

For a short demonstration, open the menu and select `1`, then `3`, then `5`. Compare CPU response times, examine the three deadlock outcomes, and open the exported `traces.txt`. Load `data/campus_4_frames.json` with option `6`, then select `2` and compare FIFO fault counts against the initial workload.

## Source map

`run.sh` dispatches to `oslab/__main__.py` or `unittest`. `oslab/workload.py` turns JSON into typed workload objects. `scheduling.py`, `memory.py`, `deadlock.py`, and `storage.py` simulate one resource each. `reporting.py` runs each policy against the same inputs and publishes the reports. `tests/` covers algorithm results, edge cases, input errors, menu recovery, and batch exports.
