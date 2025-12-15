#FROM python:3.11-slim
#
## Install nmap + required libs
#RUN apt-get update && apt-get install -y --no-install-recommends \
#    nmap \
#    libpcap0.8 \
# && rm -rf /var/lib/apt/lists/*
#
#WORKDIR /app
#
#COPY requirements.txt .
#RUN pip install --no-cache-dir -r requirements.txt
#
#COPY app/ app/
#
#ENTRYPOINT ["python", "app/main.py"]
FROM python:3.11-slim
WORKDIR /app
COPY . .
CMD ["python3", "-c", "print('python-worker placeholder running')"]
