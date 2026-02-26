#!/usr/bin/env bash
set -euo pipefail

printf '\n[1/2] Running test suite\n'
uv run pytest -q

printf '\n[2/2] Running README demo (demos/steel_profile.py)\n'
uv run python demos/steel_profile.py

if [[ "${RUN_ALL_DEMOS:-0}" == "1" ]]; then
  printf '\nRunning additional demos (RUN_ALL_DEMOS=1)\n'
  uv run python demos/plate.py
  uv run python demos/mmess_fetch.py
  uv run python demos/morlab_fetch.py
  uv run python demos/pymor_fetch.py
fi

printf '\nDone.\n'
