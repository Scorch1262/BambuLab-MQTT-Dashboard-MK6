# Drucker-Dashboard als Container (linux/amd64 und linux/arm64)
FROM python:3.12-slim

# Aktuelles FFmpeg fuer die Kameras: das der Linux-Distribution ist zu alt und kennt "-tls_verify" bei RTSP nicht
COPY --from=mwader/static-ffmpeg:8.1 /ffmpeg /usr/local/bin/ffmpeg

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DASHBOARD_DATA_DIR=/data \
    DASHBOARD_CONTAINER=1

WORKDIR /app
COPY requirements.txt .
# PyInstaller wird nur fuer die Windows-/macOS-Programme gebraucht
RUN grep -v pyinstaller requirements.txt > requirements-run.txt \
    && pip install --no-cache-dir -r requirements-run.txt
COPY app.py ftps_upload_helper.py ./
COPY drucker_dashboard drucker_dashboard

RUN useradd --uid 1000 --create-home dashboard \
    && mkdir /data && chown dashboard:dashboard /data
USER dashboard
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/status', timeout=4)"

CMD ["python", "app.py"]
