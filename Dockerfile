# Use an official pinned slim Python runtime as a parent image
FROM python:3.11-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive

# Set the working directory in the container
WORKDIR /app

# Copy requirements file first to utilize Docker build cache
COPY requirements.txt /app/

# Install the dependencies (pip network calls happen only during build)
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application source code and relevant data
COPY app.py /app/
COPY rank.py /app/
COPY src/ /app/src/
COPY "HireSense-AI logo.png" /app/
COPY data/job_description.docx /app/data/
COPY demo/ /app/demo/

# Expose Streamlit port
EXPOSE 8501

# Run the application when the container starts
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
