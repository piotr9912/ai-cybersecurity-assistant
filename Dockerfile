FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY watchline ./watchline
USER 10001:10001
EXPOSE 8080
CMD ["python","-m","uvicorn","watchline.api:app","--host","0.0.0.0","--port","8080","--no-access-log"]
