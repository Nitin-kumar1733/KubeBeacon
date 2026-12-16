FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 beacon && mkdir /data && chown beacon:beacon /data
COPY kubebeacon/ kubebeacon/
USER beacon
ENV KUBEBEACON_DB=/data/kubebeacon.db
EXPOSE 8000
CMD ["uvicorn", "kubebeacon.app:app", "--host", "0.0.0.0", "--port", "8000"]
