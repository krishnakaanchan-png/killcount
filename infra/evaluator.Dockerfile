FROM mcr.microsoft.com/devcontainers/python:1-3.12-bookworm
ARG PIP_INDEX_URL=https://pypi.org/simple
WORKDIR /app
COPY pyproject.toml /app/
COPY testguard /app/testguard
COPY killcount /app/killcount
RUN python -m pip install --no-cache-dir '.[azure]'
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "testguard.api:evaluator_application", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]