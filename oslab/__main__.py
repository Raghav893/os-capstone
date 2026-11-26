"""Menu and batch entry points for Resource Lab."""

import argparse
import logging
import sys
from pathlib import Path

from . import reporting
from .workload import Workload, load


DEFAULT_WORKLOAD = Path(__file__).resolve().parents[1] / "data" / "campus.json"
LOGGER = logging.getLogger("oslab")


def show_results(workload: Workload, modules: tuple[str, ...]) -> dict[str, list[dict]]:
    results = {}
    for module in modules:
        results[module] = reporting.calculate(workload, module)
        print("\n" + reporting.comparison(workload, module, results[module]))
    LOGGER.info("workload=%r modules=%s", workload.name, ",".join(modules))
    return results


def run_and_export(workload: Workload, modules: tuple[str, ...], output: Path) -> None:
    results = show_results(workload, modules)
    destination = reporting.publish(output, workload, results)
    LOGGER.info("exported directory=%s", destination)
    print(f"\nReports saved in {destination}")


def menu(workload: Workload, output: Path) -> None:
    choices = dict(zip("1234", reporting.LABELS))
    print("\nRESOURCE LAB\nOperating-system resource simulator")
    while True:
        print(f"\nWorkload: {workload.name}")
        for key, module in choices.items():
            print(f"  {key}  {reporting.LABELS[module]}")
        print("  5  Run all and export reports\n  6  Load another workload\n  0  Exit")
        try:
            choice = input("Select [0-6]: ").strip()
            if choice == "0":
                print("Session complete.")
                return
            if choice in choices:
                show_results(workload, (choices[choice],))
            elif choice == "5":
                run_and_export(workload, tuple(reporting.LABELS), output)
            elif choice == "6":
                location = input("Path to workload JSON (Enter to cancel): ").strip()
                if location:
                    path = Path(location).expanduser()
                    workload = load(path)
                    LOGGER.info("loaded workload=%r path=%s", workload.name, path)
                    print(f"Loaded {workload.name}.")
            else:
                raise ValueError("Select a number from 0 to 6.")
        except EOFError:
            print("\nSession complete.")
            return
        except (ValueError, OSError) as error:
            LOGGER.warning("menu action failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare OS resource-management policies on a JSON workload.")
    parser.add_argument("--workload", type=Path, default=DEFAULT_WORKLOAD, help="path to a workload JSON file")
    parser.add_argument("--output", type=Path, default=Path("runs"), help="parent folder for reports and activity log")
    parser.add_argument("--batch", action="store_true", help="run and export without opening the menu")
    parser.add_argument("--module", choices=tuple(reporting.LABELS), help="limit a batch run to one module")
    options = parser.parse_args()
    if options.module and not options.batch:
        parser.error("--module requires --batch")

    try:
        options.output.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=options.output / "activity.log", encoding="utf-8", level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s")
        workload = load(options.workload)
        LOGGER.info("loaded workload=%r path=%s", workload.name, options.workload)
        if options.batch:
            modules = (options.module,) if options.module else tuple(reporting.LABELS)
            run_and_export(workload, modules, options.output)
        else:
            menu(workload, options.output)
    except (ValueError, OSError) as error:
        LOGGER.error("run failed: %s", error)
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        LOGGER.info("session interrupted")
        print("\nSession interrupted.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
