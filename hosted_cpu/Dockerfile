FROM python:3.12-slim
RUN pip install --no-cache-dir pytest==8.4.2
WORKDIR /app
COPY --chown=1000:1000 . .
USER 1000
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python","server.py"]
