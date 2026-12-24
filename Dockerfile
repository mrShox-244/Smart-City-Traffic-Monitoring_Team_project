FROM python:3.12-slim

# Logs appear immediately; Matplotlib works without a display
ENV PYTHONUNBUFFERED=1 MPLBACKEND=Agg

WORKDIR /app

# Dependencies first, so Docker can reuse this layer
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000
CMD ["python", "app.py"]
