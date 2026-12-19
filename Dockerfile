FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
USER user
ENV PATH=/home/user/.local/bin:$PATH ORCHESTRA_DB=/tmp/orchestra.db
WORKDIR /home/user/app
COPY --chown=user project.b64 .
RUN base64 -d project.b64 > project.tgz && tar xzf project.tgz && rm project.tgz
RUN pip install --no-cache-dir -r requirements.txt
CMD ["sh","-c","rm -f /tmp/orchestra.db && python -m app.seed && python -c 'from app import seed; seed.demo_data()' && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
