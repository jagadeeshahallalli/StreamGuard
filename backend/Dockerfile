FROM python:3.13-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

RUN mkdir -p artifacts && python -m app.train_model

RUN useradd --create-home streamguard && chown -R streamguard:streamguard /app

USER streamguard

EXPOSE 8003

CMD ["sh", "-c", "export PGSSLROOTCERT=$(python -m certifi); exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8003}"]
