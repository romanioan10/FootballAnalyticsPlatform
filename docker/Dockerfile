FROM python:3.11.13-slim-bookworm AS app
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app DATA_DIR=/app/data
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY football football
COPY tests tests
COPY fixtures fixtures
COPY schemas schemas

FROM app AS spark
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless procps && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pyspark==3.5.7
ENV SPARK_LOCAL_IP=127.0.0.1
ENV PYSPARK_SUBMIT_ARGS="--master local[2] --driver-memory 768m --conf spark.sql.shuffle.partitions=2 --conf spark.ui.enabled=false --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.7 pyspark-shell"
RUN python -c "from pyspark.sql import SparkSession; s=SparkSession.builder.getOrCreate(); s.stop()"
