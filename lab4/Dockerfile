ARG PYTHON_VERSION=3.11
FROM python:${PYTHON_VERSION}-slim

ARG NUMPY_VERSION=1.26.4
ARG MATPLOTLIB_VERSION=3.9.4

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOME=/tmp \
    MPLCONFIGDIR=/tmp/mpl

WORKDIR /app

# Dependencies first (cached layer); versions are chosen per Python version.
RUN pip install numpy==${NUMPY_VERSION} matplotlib==${MATPLOTLIB_VERSION}

COPY pyproject.toml setup.py ./
COPY lr ./lr
COPY scripts ./scripts
RUN pip install --no-deps -e . && chmod -R a+rX /app

ENTRYPOINT ["python"]
