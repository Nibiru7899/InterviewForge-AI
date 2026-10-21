ARG PYTHON_IMAGE=python:3.13-slim@sha256:70729b46c69b4f1e97c4822c1af3df53a1476cf5ddc6c087c0c10bc3a5678c2f
FROM ${PYTHON_IMAGE} AS build
ARG SOURCE_DATE_EPOCH=1792454400
ENV SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH} PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /src
COPY build/locks/stage8b1-tools.txt /locks/tools.txt
RUN --mount=type=bind,source=build/stage8b1/wheels,target=/wheels pip install --no-index --no-compile --require-hashes --find-links=/wheels -r /locks/tools.txt
COPY pyproject.toml ./
COPY backend ./backend
RUN pip wheel --no-index --no-deps --no-build-isolation --wheel-dir /appwheel .

FROM ${PYTHON_IMAGE} AS runtime
ARG SOURCE_DATE_EPOCH=1792454400
ARG INSTALL_VOICE=true
ENV SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH} PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY build/locks/stage8b1-text.txt /locks/text.txt
COPY build/locks/stage8b1-voice.txt /locks/voice.txt
COPY --from=build /appwheel /appwheel
RUN --mount=type=bind,source=build/stage8b1/wheels,target=/wheels \
    case "$INSTALL_VOICE" in true) mode=voice;; false) mode=text;; *) exit 2;; esac && \
    pip install --no-index --no-compile --require-hashes --find-links=/wheels -r /locks/$mode.txt && \
    pip install --no-index --no-deps --no-compile /appwheel/*.whl && pip check
COPY backend ./backend
COPY migrations ./migrations
COPY alembic.ini ./
RUN mkdir -p /home/interviewforge/.cache/huggingface
ENV HOME=/home/interviewforge USER=interviewforge LOGNAME=interviewforge HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OTEL_SDK_DISABLED=true LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log", "--no-proxy-headers", "--limit-concurrency", "32"]
