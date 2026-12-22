FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git curl nodejs npm && rm -rf /var/lib/apt/lists/*
RUN useradd -m user
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot.py web.py .
USER user
ENV PATH=/home/user/.local/bin:$PATH
CMD ["python", "/app/bot.py"]
