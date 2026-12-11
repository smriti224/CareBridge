FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-hin tesseract-ocr-kan tesseract-ocr-tam tesseract-ocr-tel tesseract-ocr-mar tesseract-ocr-ben tesseract-ocr-mal tesseract-ocr-guj tesseract-ocr-pan tesseract-ocr-ori tesseract-ocr-asm tesseract-ocr-urd ca-certificates tzdata fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 --create-home carebridge && mkdir -p /app/data && chown carebridge /app/data
COPY app.py local_ai.py multilingual_chat.py chat_languages.json family_reports.py label_scan.py operations.py drug_catalog.py community.py india.py drug_jobs.py sync_drugs.py restore_backup.py ./
COPY static ./static
USER carebridge
ENV CAREBRIDGE_BIND=0.0.0.0 CAREBRIDGE_PORT=8000 CAREBRIDGE_MODE=pilot CAREBRIDGE_DB=/app/data/pilot.db CAREBRIDGE_SECURE_COOKIE=1 TZ=Asia/Kolkata PYTHONUNBUFFERED=1
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3).read()" || exit 1
CMD ["python", "app.py"]
