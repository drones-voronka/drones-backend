FROM python:3.11-slim
WORKDIR /uploader
RUN pip install --no-cache-dir boto3==1.35.99 httpx==0.28.1
COPY uploader.py /uploader/uploader.py
ENTRYPOINT ["python", "/uploader/uploader.py"]
