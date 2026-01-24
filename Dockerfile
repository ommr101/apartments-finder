# Multi-stage build for better caching

# Stage 1: Dependencies
FROM python:3.12-slim AS dependencies

# Set working directory
WORKDIR /app

# Install system dependencies if needed
RUN apt-get update && apt-get install -y \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file first (for better Docker layer caching)
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Stage 2: Application
FROM python:3.12-slim AS application

# Set working directory
WORKDIR /app

# Set environment variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Install system dependencies if needed
RUN apt-get update && apt-get install -y \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from dependencies stage
COPY --from=dependencies /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=dependencies /usr/local/bin /usr/local/bin

# Copy the apartments_finder directory
COPY apartments_finder/ ./apartments_finder/

# Copy the config file to the root directory
COPY apartments_finder_config.json .

# Change to the apartments_finder directory to run main.py
WORKDIR /app/apartments_finder

# Run the main.py script
CMD ["python", "main.py"]
