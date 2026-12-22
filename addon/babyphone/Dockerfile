ARG BUILD_FROM=python:3.12-slim-bookworm
FROM ${BUILD_FROM}

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY yamnet.tflite cry.json LICENSE NOTICE classifier.py ./
RUN python -c "from classifier import Classifier; Classifier()"
COPY server.py media.py run.sh ./
CMD ["/app/run.sh"]
