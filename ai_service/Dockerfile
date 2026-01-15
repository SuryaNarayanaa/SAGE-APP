# SAGE AI Service Dockerfile
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    # For Tesseract OCR
    tesseract-ocr \
    tesseract-ocr-eng \
    # For OpenCV
    libgl1-mesa-glx \
    libglib2.0-0 \
    # For audio/video processing
    ffmpeg \
    # For PDF processing
    ghostscript \
    # Build tools
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install Python dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir pip --upgrade && \
    pip install --no-cache-dir .

# Copy application code
COPY . .

# Create data directories
RUN mkdir -p data/uploads data/processed data/temp

# Expose port
EXPOSE 8000

# Run the application
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
