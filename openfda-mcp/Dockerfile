FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY http_server.py .

# Expose port 8000 for Azure Container Apps
EXPOSE 8000

# Run the server
CMD ["python", "http_server.py"]
