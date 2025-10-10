FROM python:3.13-slim-bookworm AS builder
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates
ADD https://astral.sh/uv/install.sh /uv-installer.sh
RUN sh /uv-installer.sh && rm /uv-installer.sh
ENV PATH="/root/.local/bin/:$PATH"
COPY . /api-server
WORKDIR /api-server
RUN uv venv
RUN uv pip install -r requirements.txt

FROM python:3.13-slim-bookworm
COPY --from=builder /api-server /api-server
ENV PATH="/api-server/.venv/bin:$PATH"
RUN playwright install chromium --with-deps
WORKDIR /api-server
CMD ["fastapi", "run", "main.py", "--port", "8000", "--host", "0.0.0.0"]