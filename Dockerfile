FROM python:3.12-slim
WORKDIR /uygulama
ENV PYTHONUNBUFFERED=1 TZ=Europe/Istanbul HABER_DB=/veri/haberler.db
COPY gereksinimler.txt .
RUN pip install --no-cache-dir -r gereksinimler.txt
COPY . .
RUN mkdir -p /veri
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
