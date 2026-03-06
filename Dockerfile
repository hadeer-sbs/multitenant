FROM python:3.11-slim

# Set working directory inside the container
WORKDIR /app

# Copy requirements first (Docker cache optimization)
# If requirements.txt hasn't changed, Docker skips the pip install step
COPY requirements.txt .

# Install all Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the project files
COPY . .

EXPOSE 8000