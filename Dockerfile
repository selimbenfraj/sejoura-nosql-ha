FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY db db
COPY ops ops
ENV PYTHONUNBUFFERED=1 APP_MODE=nosql APP_HOST=0.0.0.0 APP_PORT=8080
EXPOSE 8080
CMD ["python","-m","app.server"]
