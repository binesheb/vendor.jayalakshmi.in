FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn==23.0.0
RUN useradd --create-home --uid 10001 portal
COPY manage.py .
COPY config ./config
RUN chmod 0755 /app && chmod 0644 /app/manage.py && find /app/config -type d -exec chmod 0755 {} + && find /app/config -type f -exec chmod 0644 {} +
USER portal
RUN python -c "from pathlib import Path; Path('/app/config/settings.py').read_bytes()"
EXPOSE 8000
CMD ["gunicorn","--bind","0.0.0.0:8000","config.wsgi:application"]
