FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    KURPY_DATA=/data

WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY kurpy ./kurpy
RUN useradd --create-home --uid 1000 kurpy \
    && mkdir /data \
    && chown kurpy:kurpy /data
USER kurpy

VOLUME /data

CMD ["python", "-m", "kurpy"]
