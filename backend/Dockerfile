FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    U2NET_HOME=/models \
    CLOZET_DATA_DIR=/data

WORKDIR /app

COPY requirements.txt requirements-rembg.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt -r requirements-rembg.txt

# Bake the default rembg model into the image so the first upload is fast.
ARG REMBG_MODEL=u2net
RUN python -c "from rembg import new_session; new_session('${REMBG_MODEL}')"

COPY . .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
