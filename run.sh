#!/usr/bin/env bash
# Starts the inspector: creates .venv on first use, installs the requirements when they change, and passes any
# arguments (for example --solver glpk) on to app.py. Can be run from any directory.
set -euo pipefail
cd "$(dirname "$0")"

# COBRApy needs Python 3.10 or newer; the python3 that ships with macOS is 3.9.
PY=""
for cand in python3.13 python3.12 python3.11 python3.10 python3 python; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    PY="$cand"; break
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.10 or newer is required. Install it (for example 'brew install python@3.12') and run this again." >&2
  exit 1
fi

[ -d .venv ] || "$PY" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate

# Install only when a requirements file changed since the last successful install.
STAMP=.venv/.requirements.sha
NOW=$(cat requirements.txt requirements-base.txt | (shasum || sha1sum) | cut -d' ' -f1)
if [ ! -f "$STAMP" ] || [ "$(cat "$STAMP")" != "$NOW" ]; then
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt || {
    echo "Could not install the SPECTRA version of COBRApy (is git installed?). Using the standard one; blocked reactions will be found with the slower FVA method."
    python -m pip install -r requirements-base.txt
  }
  echo "$NOW" > "$STAMP"
fi

exec python app.py "$@"
