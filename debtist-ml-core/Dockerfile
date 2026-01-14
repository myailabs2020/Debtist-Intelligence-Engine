FROM python:3.9-slim

WORKDIR /app

# Install system dependencies (needed for some numeric libs)
RUN apt-get update && apt-get install -y \
    build-essential \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
# Copy Code
COPY src/ src/
COPY pipelines/ pipelines/

# Environment Variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Default Entrypoint
ENTRYPOINT ["python", "pipelines/train_pipeline.py"]