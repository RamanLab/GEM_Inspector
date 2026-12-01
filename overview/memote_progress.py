"""Tiny pytest plugin that reports MEMOTE's progress to a JSON file.

MEMOTE runs its ~70 tests through pytest. `memote.suite.api.test_model` does
not expose a progress callback, but pytest can load extra plugins by import
name (`-p overview.memote_progress`), so the worker passes this module that
way. The path of the progress file comes from the MEMOTE_PROGRESS_FILE
environment variable, set by the job manager (overview/memote_jobs.py).

Only the standard library is used here on purpose: this module is imported
inside the worker process, before any of the app's own code is needed.
"""
import json
import os
import time

_PATH = os.environ.get("MEMOTE_PROGRESS_FILE")
_state = {"stage": "testing", "done": 0, "total": 0, "current": ""}


def _write():
    if not _PATH:
        return
    tmp = _PATH + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(_state, fh)
        os.replace(tmp, _PATH)
    except OSError:
        # The reader may have the file open for a moment (Windows); the next
        # update will go through, so skipping one is harmless.
        pass


def pytest_collection_modifyitems(items, config):
<<<<<<< HEAD
    """Drop tests named in MEMOTE_SKIP (set by the job manager when the user chose the faster run)."""
=======
    """Drop tests named in MEMOTE_SKIP (set by the job manager after a test stalls)."""
>>>>>>> 01bb7d8238d31639843adca37afbf394a2a8d144
    skip = {n for n in os.environ.get("MEMOTE_SKIP", "").split(",") if n}
    if not skip:
        return
    kept = [i for i in items if i.name.split("[")[0] not in skip]
    items[:] = kept


def pytest_runtest_logstart(nodeid, location):
    # Lets the job manager tell which test is running if one never returns.
    _state["running"] = nodeid.split("::")[-1].split("[")[0]
<<<<<<< HEAD
    _state["running_since"] = time.time()
=======
>>>>>>> 01bb7d8238d31639843adca37afbf394a2a8d144
    _write()


def pytest_collection_finish(session):
    _state["total"] = len(session.items)
    _write()


def pytest_runtest_logreport(report):
    # Every test emits exactly one "teardown" report, whether it passed,
    # failed or was skipped, so counting those gives a clean progress figure.
    if report.when == "teardown":
        _state["done"] += 1
        _state["current"] = report.nodeid.split("::")[-1]
        _write()
