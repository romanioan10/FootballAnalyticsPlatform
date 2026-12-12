"""Single writer. Kafka offsets commit only after events, archive and views succeed."""
from pydantic import ValidationError
from pyspark.sql import SparkSession, functions as F
from .ledger import accept
from .ingest import DATA
from .producer import TOPIC
from .store import db
from .mongo_schema import STREAMING, ensure_validators

# Explicit types keep nullable player_id usable even when every value is null.
DDL = """simulation_id string,event_id string,sequence_no int,event_type string,outcome string,
team_id int,home_team_id int,away_team_id int,match_clock_minute int,player_id int,
competition string,season string,event_timestamp string,schema_version int,calibration_source string"""


def ensure_indexes(database):
    ensure_validators(database, STREAMING)
    database.simulation_events.create_index([("simulation_id", 1), ("event_id", 1)], unique=True)
    database.simulation_events.create_index([("simulation_id", 1), ("sequence_no", 1)], unique=True)


def decode(source):
    """Kafka rows -> key, raw value, offset position and the Spark-side v1 decode."""
    return (source.selectExpr("cast(value as string) value", "cast(key as string) key", "partition", "offset")
            .withColumn("parsed", F.from_json("value", DDL)))


def process(frame, batch_id):
    database = db()
    affected = set()
    quarantined = 0
    for msg in frame.orderBy("partition", "offset").toLocalIterator():
        try:
            parsed = msg.parsed.asDict() if msg.parsed is not None else {}
            affected.add(accept(database, msg.key, msg.value, parsed))
        except (ValidationError, ValueError, TypeError) as err:
            quarantined += 1
            database.simulation_quarantine.replace_one(
                {"_id": f"{msg.partition}/{msg.offset}"},
                {"reason": str(err)[:1500], "payload": str(msg.value)[:8000], "batch": batch_id}, upsert=True)
    if quarantined:
        print(f"stream batch={batch_id} quarantined={quarantined}", flush=True)
    for sid in sorted(affected):
        records = list(database.simulation_events.find({"simulation_id": sid}, {"_id": 0}))
        events = frame.sparkSession.createDataFrame(records, DDL)
        goals = F.col("outcome") == "goal"
        measures = {"home_score": goals & (F.col("team_id") == F.col("home_team_id")),
                    "away_score": goals & (F.col("team_id") == F.col("away_team_id")),
                    "shots": F.col("event_type") == "shot", "pass_attempts": F.col("event_type") == "pass",
                    "completed_passes": F.col("outcome") == "completed", "fouls": F.col("event_type") == "foul"}
        summary = events.agg(F.count("*").alias("events"), F.max("match_clock_minute").alias("minute"),
                             F.first("home_team_id").alias("home_team_id"), F.first("away_team_id").alias("away_team_id"),
                             *[F.sum(test.cast("int")).alias(name) for name, test in measures.items()]).first().asDict()
        events.coalesce(1).write.mode("overwrite").parquet(str(DATA / "synthetic" / f"simulation_id={sid}"))
        database.simulation_summaries.replace_one({"_id": sid}, dict(simulation_id=sid, **summary), upsert=True)
        print(f"stream batch={batch_id} simulation={sid} events={summary['events']}", flush=True)


def main():
    ensure_indexes(db())
    spark = SparkSession.builder.appName("simulation-stream").getOrCreate()
    source = (spark.readStream.format("kafka").option("kafka.bootstrap.servers", "kafka:9092")
              .option("subscribe", TOPIC).option("startingOffsets", "earliest")
              .option("maxOffsetsPerTrigger", 300).load())
    (decode(source).writeStream.foreachBatch(process).option("checkpointLocation", "/state/checkpoints/v1")
     .trigger(processingTime="5 seconds").start().awaitTermination())


if __name__ == "__main__":
    main()
