FROM python:3.11-slim

# Security: run as non-root
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser

WORKDIR /app

# Install dependencies first (layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Remove example env file so it is never accidentally used at runtime
RUN rm -f .env.example

# Drop privileges
USER appuser

# Health check — just verify the process can import the config
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "from config import Config; Config().validate()" || exit 1

CMD ["python", "main.py"]
