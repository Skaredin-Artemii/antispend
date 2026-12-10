FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends libmagic1 \
    && rm -rf /var/lib/apt/lists/*

ARG PIP_EXTRAS=""
COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip setuptools \
    && pip install --no-cache-dir ".${PIP_EXTRAS}"

COPY --chown=65534:65534 . .
RUN mkdir /pdf-spool && chown 65534:65534 /app /pdf-spool
USER 65534:65534

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
