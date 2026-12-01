FROM python:3.12-slim
WORKDIR /srv/app
COPY app/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY app /srv/app
COPY processing /srv/processing
RUN python /srv/app/patch_streamlit_index.py
ENV PYTHONPATH=/srv
USER 65534:65534
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
