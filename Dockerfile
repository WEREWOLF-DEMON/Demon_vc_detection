FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Model build ke time hi download, taaki restart par deri na ho
ENV HF_HOME=/app/hf
RUN python -c "from faster_whisper.utils import download_model as d; d('base'); d('small')"
COPY . .
# Kai bhashaon ki gaali list (LDNOOBW, CC BY 4.0)
RUN python get_words.py
CMD ["python", "-u", "main.py"]
