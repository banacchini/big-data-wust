FROM flink:2.3.0-java17

USER root

#instalujemy uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv 

ENV UV_PYTHON_INSTALL_DIR=/opt/python
# tworzymy venva i instalujemy flinka
RUN uv venv --python 3.12 /opt/pyflink-venv \
 && uv pip install --python /opt/pyflink-venv/bin/python apache-flink==2.3.0

ENV PATH="/opt/pyflink-venv/bin:${PATH}"


USER flink