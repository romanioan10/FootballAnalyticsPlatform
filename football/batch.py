"""Local Spark season results and explicitly sample-scoped event metrics."""
import hashlib
import json
from datetime import datetime, timezone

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


def tally(condition):
    return F.sum(condition.cast("int"))


def event_metrics():
    return [tally(F.col("kind") == "Shot").alias("shots"),
            tally(F.col("kind") == "Pass").alias("pass_attempts"),
            tally((F.col("kind") == "Pass") & F.col("complete")).alias("completed_passes")]


def main():
    report = audit()
    selection, fixtures, _ = inputs()
    spark = SparkSession.builder.appName("historical-batch").getOrCreate()
    curated = DATA / "curated/competition=la_liga/season=2015_2016"
    matches = spark.createDataFrame(fixtures, MATCH)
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
    for frame, name in ((matches, "matches"), (events, "events")):
        frame.write.mode("overwrite").parquet(str(curated / name))

    sides = [matches.select("match_id", F.col(s + "_id").alias("team_id"), F.col(s).alias("name"),
                            F.col(gf).alias("gf"), F.col(ga).alias("ga"))
             for s, gf, ga in [("home", "hg", "ag"), ("away", "ag", "hg")]]
    teams = sides[0].union(sides[1]).groupBy("team_id", "name").agg(
        F.countDistinct("match_id").alias("matches_played"), tally(F.expr("gf > ga")).alias("wins"),
        tally(F.expr("gf = ga")).alias("draws"), tally(F.expr("gf < ga")).alias("losses"),
        F.sum("gf").alias("goals_for"), F.sum("ga").alias("goals_against"))
    teams = teams.withColumn("points", F.expr("3 * wins + draws")).join(
        events.groupBy("team_id").agg(F.countDistinct("match_id").alias("event_matches"),
                                      *event_metrics()), "team_id", "left").fillna({"event_matches": 0})
    teams = teams.withColumn("pass_completion_pct", F.expr("100.0D * completed_passes / nullif(pass_attempts,0)"))
    players = events.filter("player_id is not null").groupBy("player_id", "team_id").agg(
        F.min("player").alias("name"), *event_metrics())
    rate_metrics = [*event_metrics(), tally(F.col("goal")).alias("goals"),
                    tally(F.col("kind") == "Foul Committed").alias("fouls")]
    total = events.agg(*rate_metrics).first().asDict()
    if (total["shots"], total["pass_attempts"], total["completed_passes"]) != (
            report["shots"], report["passes"], report["completed_passes"]):
        raise ValueError("Spark totals disagree with independent source counts")
    inputs_hash = sorted((r["path"], r["sha256"]) for r in json.loads((DATA / "manifest.json").read_bytes()))
    generation = hashlib.sha256(json.dumps(["metrics-v1", inputs_hash]).encode()).hexdigest()
    stamp = datetime.now(timezone.utc).isoformat()
    database = db()
    for name, frame, keys in [("teams", teams, ["team_id"]), ("players", players, ["player_id", "team_id"])]:
        collection = database["historical_" + name]
        collection.create_index([("generation", 1)] + [(k, 1) for k in keys], unique=True)
        operations = []
        for row in frame.collect():
            doc = dict(row.asDict(), generation=generation, processed_at=stamp, source="StatsBomb Open Data")
            key = {k: doc[k] for k in ["generation", *keys]}
            operations.append(ReplaceOne(key, doc, upsert=True))
        if operations:
            collection.bulk_write(operations)
    overview = dict(report, processed_at=stamp, generation=generation, source_csv=selection["csv"],
                    source="StatsBomb Open Data", **{"league_goals":sum(m["hg"]+m["ag"] for m in fixtures)})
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
    print(json.dumps(overview))
    spark.stop()


if __name__ == "__main__":
    main()
