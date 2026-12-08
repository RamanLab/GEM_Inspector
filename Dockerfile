FROM python:3.12-slim

# GIT_PYTHON_REFRESH=quiet: MEMOTE imports GitPython, which otherwise raises if it cannot find git at import time.
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PORT=8080 \
    GEM_SOLVER=auto GEM_THREADS=2 GEM_PROCESSES=2 GEM_HOSTED=1 \
    GIT_PYTHON_REFRESH=quiet

WORKDIR /app

# git: needed to install the SPECTRA version of COBRApy and by MEMOTE.
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-base.txt ./
RUN pip install -r requirements.txt

# --chown here, not a recursive chown afterwards: that would copy every file into a second image layer.
RUN useradd --create-home appuser
COPY --chown=appuser . .
USER appuser

EXPOSE 8080

# One worker, because loaded models are cached in process memory. Threads serve concurrent requests; analyses on the
# same model take turns (see core/shared.py), so threads never use one solver at the same moment.
CMD exec gunicorn --bind :$PORT --workers 1 --threads 8 --timeout 0 app:app
