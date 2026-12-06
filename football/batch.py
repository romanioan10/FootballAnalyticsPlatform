"""Local Spark season results and explicitly sample-scoped event metrics."""
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from pyspark.sql import SparkSession, functions as F
from pymongo import ReplaceOne

from .audit import audit, inputs
from .ingest import DATA, RAW, save_json
from .store import db

EVENT = """id string, minute int, team struct<id:int>, player struct<id:int,name:string>,
type struct<name:string>, pass struct<outcome:struct<name:string>>,
shot struct<outcome:struct<name:string>>"""
MATCH = """match_id int,date string,home string,away string,home_id int,away_id int,
hg int,ag int,join_status string,csv_hg int,csv_ag int,api_join_status string"""
COMPETITION_ID, SEASON_ID = 11, 27
MAX_PARQUET_ROWS = 100_000


def tally(condition):
    return F.sum(condition.cast("int"))


def event_metrics():
    return [tally(F.col("kind") == "Shot").alias("shots"),
            tally(F.col("kind") == "Pass").alias("pass_attempts"),
            tally((F.col("kind") == "Pass") & F.col("complete")).alias("completed_passes")]


def team_metrics(matches, events):
    sides = [matches.select("match_id", F.col(s + "_id").alias("team_id"), F.col(s).alias("name"),
                            F.col(gf).alias("gf"), F.col(ga).alias("ga"))
             for s, gf, ga in [("home", "hg", "ag"), ("away", "ag", "hg")]]
    teams = sides[0].union(sides[1]).groupBy("team_id").agg(
        F.min("name").alias("name"), F.countDistinct("match_id").alias("matches_played"),
        tally(F.expr("gf > ga")).alias("wins"),
        tally(F.expr("gf = ga")).alias("draws"), tally(F.expr("gf < ga")).alias("losses"),
        F.sum("gf").alias("goals_for"), F.sum("ga").alias("goals_against"))
    teams = teams.withColumns({"points": F.expr("3 * wins + draws"),
                               "goal_difference": F.expr("goals_for - goals_against")}).join(
        events.groupBy("team_id").agg(F.countDistinct("match_id").alias("event_matches"),
                                      *event_metrics()), "team_id", "left").fillna({"event_matches": 0})
    return teams.withColumn("pass_completion_pct", F.expr("100.0D * completed_passes / nullif(pass_attempts,0)"))


def publish_parquet(spark, destination, tables):
    destination.parent.mkdir(parents=True, exist_ok=True)
    previous = destination.with_name("." + destination.name + ".previous")
    # Recover the last successful pair if interrupted between the two renames.
    if previous.exists():
        if destination.exists():
            shutil.rmtree(previous)
        else:
            previous.rename(destination)
    evidence = {}
    with TemporaryDirectory(prefix=".batch-", dir=destination.parent) as temp:
        prepared = Path(temp) / "tables"
        for name, frame, expected_rows in tables:
            path = prepared / name
            output = frame.coalesce(1) if expected_rows <= MAX_PARQUET_ROWS else frame
            output.write.option("maxRecordsPerFile", MAX_PARQUET_ROWS).parquet(str(path))
            stored = spark.read.parquet(str(path))
            if stored.count() != expected_rows or stored.dtypes != frame.dtypes:
                raise ValueError(f"Parquet read-back failed for {name}")
            sizes = [part.stat().st_size for part in path.glob("*.parquet")]
            evidence[name] = dict(rows=expected_rows, columns=dict(stored.dtypes),
                                  spark_partitions=output.rdd.getNumPartitions(), files=len(sizes),
                                  bytes=sum(sizes), largest_file_bytes=max(sizes, default=0))
        if destination.exists():
            destination.rename(previous)
        try:
            prepared.rename(destination)
        except OSError:
            if previous.exists():
                previous.rename(destination)
            raise
        if previous.exists():
            shutil.rmtree(previous)
    return evidence


def run(spark, report, selection, fixtures):
    started = perf_counter()
    curated = DATA / "curated/competition=la_liga/season=2015_2016"
    matches = spark.createDataFrame(fixtures, MATCH).withColumn("date", F.to_date("date", "yyyy-MM-dd"))
    if matches.filter("date is null").take(1):
        raise ValueError("Invalid fixture date in StatsBomb season metadata")
    paths = [str(RAW / f"statsbomb/events/{i}.json") for i in selection["selected"]]
    raw = spark.read.schema(EVENT).option("multiLine", True).json(paths)
    events = raw.select(F.col("id").alias("event_id"),
                        F.regexp_extract(F.input_file_name(), r"/(\d+)\.json$", 1).cast("int").alias("match_id"),
                        "minute", F.col("team.id").alias("team_id"), F.col("player.id").alias("player_id"),
                        F.col("player.name").alias("player"), F.col("type.name").alias("kind"),
                        ((F.col("type.name") == "Pass") & F.col("pass.outcome").isNull()).alias("complete"),
                        (F.coalesce(F.col("shot.outcome.name"), F.lit("")) == "Goal").alias("goal")).cache()
    if events.filter("match_id is null").take(1) or events.count() != report["events"]:
        raise ValueError("Spark event ingestion differs from raw audit")
    teams = team_metrics(matches, events).collect()
    sample = report["sample_team"]
    sample_team = next(row.asDict() for row in teams if row.team_id == sample["team_id"])
    if any(sample_team[key] != value for key, value in sample.items()):
        raise ValueError("Spark sample team results disagree with independent source counts")
    players = events.filter("player_id is not null").groupBy("player_id", "team_id").agg(
        F.min("player").alias("name"), *event_metrics())
    rate_metrics = [*event_metrics(), tally(F.col("goal")).alias("goals"),
                    tally(F.col("kind") == "Foul Committed").alias("fouls")]
    total = events.agg(*rate_metrics).first().asDict()
    if (total["shots"], total["pass_attempts"], total["completed_passes"]) != (
            report["shots"], report["passes"], report["completed_passes"]):
        raise ValueError("Spark totals disagree with independent source counts")
    parquet = publish_parquet(spark, curated, (("matches", matches, len(fixtures)),
                                                ("events", events, report["events"])))
    inputs_hash = sorted((r["path"], r["sha256"]) for r in json.loads((DATA / "manifest.json").read_bytes()))
    generation = hashlib.sha256(json.dumps(["metrics-v2", inputs_hash]).encode()).hexdigest()
    stamp = datetime.now(timezone.utc).isoformat()
    database = db()
    scope = dict(competition_id=COMPETITION_ID, season_id=SEASON_ID)
    database.historical_teams.create_index([("generation", 1), ("points", -1), ("team_id", 1)])
    database.historical_players.create_index(
        [("generation", 1), ("completed_passes", -1), ("player_id", 1), ("team_id", 1)])
    for name, rows, keys in [("teams", teams, ["team_id"]), ("players", players.collect(), ["player_id", "team_id"])]:
        collection = database["historical_" + name]
        collection.create_index([("generation", 1)] + [(k, 1) for k in keys], unique=True)
        operations = []
        for row in rows:
            doc = dict(row.asDict(), **scope, generation=generation, processed_at=stamp, source="StatsBomb Open Data")
            key = {k: doc[k] for k in ["generation", *keys]}
            operations.append(ReplaceOne(key, doc, upsert=True))
        if operations:
            collection.bulk_write(operations)
    overview = dict(report, **scope, processed_at=stamp, generation=generation, source_csv=selection["csv"],
                    source="StatsBomb Open Data", league_goals=sum(m["hg"] + m["ag"] for m in fixtures))
    database.historical_overview.replace_one({"_id": "11/27"}, overview, upsert=True)
    def rates(row):
        return dict(weights=[row["pass_attempts"], row["shots"], row["fouls"]],
                    completion=row["completed_passes"] / max(1, row["pass_attempts"]),
                    goal=row["goals"] / max(1, row["shots"]))

    team_rates = events.groupBy("team_id").agg(F.countDistinct("match_id").alias("n"), *rate_metrics)
    calibration = dict(**rates(total), source="pooled StatsBomb sample", matches=selection["selected"],
                       teams=sorted({m[s] for m in fixtures for s in ("home_id", "away_id")}),
                       by_team={str(r.team_id): rates(r) for r in team_rates.filter(
                           "n >= 3 AND shots > 0 AND pass_attempts > 0").collect()})
    save_json(DATA / "calibration.json", calibration)
    save_json(DATA / "batch_report.json",
              dict(**scope, generation=generation, selected_match_ids=selection["selected"],
                   fixture=report["sample"], sample_team=sample_team,
                   parquet=parquet, batch_seconds=round(perf_counter() - started, 3)))
    print(json.dumps(overview))


def main():
    report = audit()
    selection, fixtures, _ = inputs()
    spark = SparkSession.builder.appName("historical-batch").getOrCreate()
    try:
        run(spark, report, selection, fixtures)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
