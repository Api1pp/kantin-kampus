FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt gunicorn==23.0.0 \
    && mkdir -p /data && chown 10001:10001 /data
COPY app.py test_app.py wsgi.py ./
USER 10001:10001
RUN python -m unittest discover -s . -p "test_app.py" -b
CMD ["gunicorn","--preload","--bind","0.0.0.0:5000","--workers","1","--threads","4","--timeout","45","wsgi:app"]
