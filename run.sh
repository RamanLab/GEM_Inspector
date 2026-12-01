#!/usr/bin/env bash
set -e
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt || {
  echo "Could not install the SPECTRA version of COBRApy (is git installed?). Using the standard one; blocked reactions will be found with the slower FVA method."
  python3 -m pip install -r requirements-base.txt
}
python3 app.py
