#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
export PYTHONPATH="$project_dir${PYTHONPATH:+:$PYTHONPATH}"

python_bin=${PYTHON_BIN:-}
if [[ -z "$python_bin" ]]; then
    # Git Bash on Windows commonly exposes the working interpreter as python.
    if [[ ${OS:-} == Windows_NT ]] && command -v python >/dev/null 2>&1; then
        python_bin=python
    elif command -v python3 >/dev/null 2>&1; then
        python_bin=python3
    elif command -v python >/dev/null 2>&1; then
        python_bin=python
    else
        printf 'Python 3.10 or later is required. Set PYTHON_BIN to its executable.\n' >&2
        exit 127
    fi
fi

action=${1:-menu}
if [[ $# -gt 0 ]]; then shift; fi
case "$action" in
    menu) exec "$python_bin" -m oslab "$@" ;;
    demo) exec "$python_bin" -m oslab --batch "$@" ;;
    test) exec "$python_bin" -m unittest discover -s "$project_dir/tests" -v "$@" ;;
    -h|--help|help)
        printf 'Usage: bash run.sh [menu|demo|test] [options]\n'
        printf 'Run "bash run.sh demo --help" for workload and report options.\n'
        ;;
    *) printf 'Unknown action: %s. Run bash run.sh --help.\n' "$action" >&2; exit 2 ;;
esac
