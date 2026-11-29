FROM python:3.12-slim
WORKDIR /srv
COPY processing/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY processing /srv/processing
USER 65534:65534
CMD ["uvicorn", "processing.api:app", "--host", "0.0.0.0", "--port", "8000"]
