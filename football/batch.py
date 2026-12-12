"""Local Spark season results and explicitly sample-scoped event metrics."""
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from pyspark.sql import SparkSession, Window, functions as F
from pymongo import ReplaceOne

from .audit import audit, inputs
from .ingest import DATA, RAW, save_json
from .store import db
from .mongo_schema import HISTORICAL, ensure_validators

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


def team_history(matches):
    """Official fixture results from each participant's perspective, in played order."""
    sides = []
    for side, other, gf, ga, venue in (("home", "away", "hg", "ag", "home"),
                                       ("away", "home", "ag", "hg", "away")):
        sides.append(matches.select(
            "match_id", "date", F.col(side + "_id").alias("team_id"),
            F.col(side).alias("name"), F.col(other + "_id").alias("opponent_id"),
            F.col(other).alias("opponent"), F.lit(venue).alias("venue"),
            F.col(gf).alias("goals_for"), F.col(ga).alias("goals_against")))
    history = sides[0].unionByName(sides[1]).withColumn(
        "result", F.when(F.col("goals_for") > F.col("goals_against"), "W")
        .when(F.col("goals_for") == F.col("goals_against"), "D").otherwise("L"))
    history = history.withColumns({
        "points": F.when(F.col("result") == "W", 3).when(F.col("result") == "D", 1).otherwise(0),
        "goal_difference": F.col("goals_for") - F.col("goals_against")})
    ordered = Window.partitionBy("team_id").orderBy("date", "match_id")
    cumulative = ordered.rowsBetween(Window.unboundedPreceding, Window.currentRow)
    history = history.withColumn("match_number", F.row_number().over(ordered))
    for metric in ("points", "goals_for", "goals_against", "goal_difference"):
        history = history.withColumn("cumulative_" + metric, F.sum(metric).over(cumulative))
    # ISO dates sort chronologically in Mongo and avoid unsupported BSON date objects.
    return history.withColumn("date", F.date_format("date", "yyyy-MM-dd"))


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
    database = db()
    ensure_validators(database, HISTORICAL)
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
    history = team_history(matches).collect()
    if len(history) != 2 * len(fixtures) or len({(r.team_id, r.match_id) for r in history}) != len(history):
        raise ValueError("Historical fixture perspectives are missing or duplicated")
    latest = {r.team_id: r for r in sorted(history, key=lambda r: (r.date, r.match_id))}
    for team in teams:
        last = latest[team.team_id]
        if last.match_number != team.matches_played or any(
                last["cumulative_" + metric] != team[metric]
                for metric in ("points", "goals_for", "goals_against", "goal_difference")):
            raise ValueError("Historical timeline disagrees with season totals")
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
    generation = hashlib.sha256(json.dumps(["metrics-v3-team-history", inputs_hash]).encode()).hexdigest()
    stamp = datetime.now(timezone.utc).isoformat()
    scope = dict(competition_id=COMPETITION_ID, season_id=SEASON_ID)
    database.historical_teams.create_index([("generation", 1), ("points", -1), ("team_id", 1)])
    database.historical_players.create_index(
        [("generation", 1), ("completed_passes", -1), ("player_id", 1), ("team_id", 1)])
    database.historical_team_matches.create_index(
        [("generation", 1), ("team_id", 1), ("date", 1), ("match_id", 1)])
    for name, rows, keys in [("teams", teams, ["team_id"]),
                             ("players", players.collect(), ["player_id", "team_id"]),
                             ("team_matches", history, ["team_id", "match_id"])]:
        collection = database["historical_" + name]
        collection.create_index([("generation", 1)] + [(k, 1) for k in keys], unique=True)
        operations = []
        for row in rows:
            doc = dict(row.asDict(), **scope, generation=generation, processed_at=stamp, source="StatsBomb Open Data")
            key = {k: doc[k] for k in ["generation", *keys]}
            operations.append(ReplaceOne(key, doc, upsert=True))
        if operations:
            collection.bulk_write(operations)
    overview = dict(report, **scope, history_version=1, team_match_rows=len(history),
                    processed_at=stamp, generation=generation, source_csv=selection["csv"],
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
                   team_match_rows=len(history), parquet=parquet,
                   batch_seconds=round(perf_counter() - started, 3)))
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
