# Build Stage
FROM python:3.9-slim AS builder

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Runtime Stage (Distroless)
# Google's highly secure, minimal image
FROM gcr.io/distroless/python3

WORKDIR /app
COPY --from=builder /install /usr/local/lib/python3.9/site-packages
COPY src/ /app/src/

# Set Python Path to include installed packages
ENV PYTHONPATH=/usr/local/lib/python3.9/site-packages:/app

# CMD syntax is slightly different in Distroless (No shell)
CMD ["src/main.py"] 
# Note: You might need to adjust entrypoint to point strictly to uvicorn executable 
# or use a python wrapper. 
# Simpler Enterprise Alternative: Use 'python:3.9-alpine' or stick to slim 
# but remove shell access manually if Distroless is too complex for CI setup.