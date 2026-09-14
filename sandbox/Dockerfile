FROM mcr.microsoft.com/devcontainers/python:1-3.12-bookworm
COPY .build/wheels /opt/wheels
RUN python -m pip install --no-index --find-links=/opt/wheels pytest==8.4.2 coverage==7.10.6 && rm -rf /opt/wheels
COPY testguard/worker.py /opt/testguard/worker.py
ENV PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
USER 65532:65532
WORKDIR /tmp