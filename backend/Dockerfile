FROM python:3.12-slim

# Moteur OCR pour les images scannées (+ données de langue française)
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra \
    && rm -rf /var/lib/apt/lists/*

ENV TESSERACT_CMD=/usr/bin/tesseract

WORKDIR /code

# Copier d'abord les dépendances seules : Docker met cette étape en cache
# et ne la refait que si requirements.txt change (pas à chaque modif de code)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
