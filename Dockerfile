FROM python:3.12-slim
WORKDIR /srv/store-intelligence
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV STORE_INTEL_DB=/srv/store-intelligence/data/store_intel.sqlite3
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY pipeline ./pipeline
COPY tests ./tests
COPY README.md DESIGN.md CHOICES.md ./
RUN mkdir -p data
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
