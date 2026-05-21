FROM python:3.13-slim

WORKDIR /app

# Install vendor wheel first (SAP Cloud SDK)
COPY vendor/ /app/vendor/
RUN pip install --no-cache-dir /app/vendor/*.whl

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY app/ /app/

EXPOSE 5000

CMD ["python", "main.py"]
