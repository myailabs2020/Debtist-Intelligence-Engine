FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/

# Default entrypoint runs the drift analyzer
# Can be overridden to run GDPR worker
CMD ["python", "-c", "from src.monitoring.drift_analyzer import DriftAnalyzer; DriftAnalyzer().run_analysis()"]