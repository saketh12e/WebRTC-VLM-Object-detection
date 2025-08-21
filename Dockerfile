# Multi-stage build for WebRTC Multi-Object Detection Demo
FROM python:3.11-slim as base

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    cmake \
    pkg-config \
    libavformat-dev \
    libavcodec-dev \
    libavdevice-dev \
    libavutil-dev \
    libswscale-dev \
    libswresample-dev \
    libavfilter-dev \
    libopencv-dev \
    python3-opencv \
    wget \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Create models directory and download YOLOv5n model
RUN mkdir -p /app/models
RUN wget -O /app/models/yolov5n.onnx \
    https://github.com/ultralytics/yolov5/releases/download/v7.0/yolov5n.onnx || \
    echo "Model download failed, will use dummy model"

# Copy application code
COPY backend/ ./backend/
COPY frontend/ ./frontend/
COPY static/ ./static/
COPY database/ ./database/
COPY models/ ./models/

# Create necessary directories
RUN mkdir -p /app/database /app/logs

# Set permissions
RUN chmod +x /app/backend/*.py

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash app && \
    chown -R app:app /app

# Switch to non-root user
USER app

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Default command
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]