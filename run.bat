@echo off
python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Could not install the SPECTRA version of COBRApy - is git installed? Using the standard one; blocked reactions will be found with the slower FVA method.
  python -m pip install -r requirements-base.txt
)
python app.py
