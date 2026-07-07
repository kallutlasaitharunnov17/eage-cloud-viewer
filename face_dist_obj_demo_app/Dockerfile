# ==========================================
# 🐳 Dockerfile for Face & Object Vision App
# ==========================================

# Use official Python 3.11 slim image
FROM python:3.11-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive

# Set the working directory in the container
WORKDIR /app

# Install system dependencies
# - build-essential, cmake, g++: Required to compile C/C++ extensions (e.g., insightface)
# - git: Required because some dependencies in requirements.txt (e.g., whisperx) are installed directly from Git
# - libgl1, libglib2.0-0, libsm6, libxext6, libxrender-dev: Required for OpenCV / MediaPipe image processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    git \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    && rm -rf /var/lib/apt/lists/*

# Upgrade pip to the latest version
RUN pip install --no-cache-dir --upgrade pip

# Pre-install numpy and cython.
# ⚠️ CRITICAL: insightface's setup.py imports numpy during installation to fetch
# header paths. If numpy isn't already installed in the environment, 'pip install -r requirements.txt' will fail.
RUN pip install --no-cache-dir numpy==1.26.2 cython

# Copy requirements.txt first to leverage Docker layer caching
COPY requirements.txt .

# Install application dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download InsightFace buffalo_l models during build.
# This prevents downloading lag / timeouts during the first runtime image request.
# (YOLO models in models/ folder are local and will be copied over)
RUN python -c "from insightface.app import FaceAnalysis; FaceAnalysis(name='buffalo_l')"

# Create directories for incoming images and processing results
RUN mkdir -p Images results/face results/distance results/object

# Copy the rest of the application files (excluding files in .dockerignore)
COPY . .

# Expose Streamlit default port
EXPOSE 8501

# Run the Streamlit application
ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
