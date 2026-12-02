# syntax=docker/dockerfile:1
# ---- build stage: install dependencies into an isolated prefix ----
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---- runtime stage: small image, non-root user ----
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
RUN useradd --create-home --uid 1000 appuser
WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=appuser:appuser fs_tools.py llm_file_assistant.py mock_provider.py demo.py generate_sample_data.py ./
COPY --chown=appuser:appuser resumes ./resumes
RUN mkdir -p output && chown appuser:appuser output
USER appuser

# Default: interactive chat. Pass a query to run once:
#   docker run --rm <image> "Find resumes mentioning Python experience"
ENTRYPOINT ["python", "llm_file_assistant.py"]
CMD ["--interactive"]
