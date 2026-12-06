FROM python:3.11-slim

# Thư viện hệ thống cho OpenCV và Paddle
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-app.txt .
RUN pip install --no-cache-dir -r requirements-app.txt

COPY . .
ENV PUBLIC_MODE=1 PYTHONUNBUFFERED=1
EXPOSE 7860
# SERPER_API_KEY và APP_PASSWORD đặt trong phần Secrets của nơi host, không ghi vào file này
CMD ["streamlit", "run", "app.py", "--server.port=7860", "--server.address=0.0.0.0", "--browser.gatherUsageStats=false"]
