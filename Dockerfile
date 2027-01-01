FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ALERTS_DB=/data/alerts.db
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001:10001 /data
COPY weekly.py exposure.py tor_status.py page_search.py app.py db.py maintenance.py main.py scraper.py alerts.py ./
COPY templates/ templates/
COPY static/ static/
USER 10001:10001
EXPOSE 5000
HEALTHCHECK --interval=20s --timeout=5s --start-period=5s --retries=3 CMD ["python","-c","from urllib.request import urlopen; urlopen('http://127.0.0.1:5000/healthz', timeout=3)"]
CMD ["waitress-serve","--listen=0.0.0.0:5000","app:app"]
