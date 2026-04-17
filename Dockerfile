FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

HEALTHCHECK --interval=5m --timeout=30s --start-period=30s --retries=3 \
    CMD python -c "import os, time; age = time.time() - os.path.getmtime('/tmp/meteop.heartbeat'); exit(0 if age < 400 else 1)"

CMD ["python", "main.py"]
