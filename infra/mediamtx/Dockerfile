FROM python:3.12-alpine AS deps
RUN pip install --no-cache-dir --target /pkgs boto3==1.35.99 httpx==0.28.1

FROM bluenviron/mediamtx:1.11.3-ffmpeg
RUN apk add --no-cache python3 curl
ENV PYTHONPATH=/usr/local/lib/uploader-pkgs
COPY --from=deps /pkgs /usr/local/lib/uploader-pkgs
COPY services/media-uploader/uploader.py /usr/local/bin/uploader.py
