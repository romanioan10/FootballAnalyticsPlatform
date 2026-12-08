from datetime import date
from pathlib import Path

import pytest

spark_sql = pytest.importorskip("pyspark.sql")

from football.batch import MAX_PARQUET_ROWS, publish_parquet, team_history, team_metrics


def test_team_metrics_and_parquet_rerun(tmp_path):
    spark = (spark_sql.SparkSession.builder.master("local[2]")
             .appName("historical-batch-test").config("spark.ui.enabled", "false")
             .config("spark.sql.shuffle.partitions", "2").getOrCreate())
    try:
        matches = spark.createDataFrame([
            (1, 220, "Real Madrid", 1041, "Sporting Gijón", 5, 1),
            (2, 220, "Real Madrid", 1041, "Sporting Gijón", 2, 2),
            (3, 1041, "Sporting Gijón", 220, "Real Madrid", 3, 0),
        ], "match_id int, home_id int, home string, away_id int, away string, hg int, ag int")
        events = spark.createDataFrame([
            (1, 220, "Pass", True), (1, 220, "Pass", False), (1, 220, "Shot", False),
        ], "match_id int, team_id int, kind string, complete boolean")
        teams = {row.team_id: row for row in team_metrics(matches, events).collect()}
        observed = teams[220]
        assert (observed.wins, observed.draws, observed.losses, observed.points) == (1, 1, 1, 4)
        assert (observed.goals_for, observed.goals_against, observed.goal_difference) == (7, 6, 1)
        assert (observed.event_matches, observed.shots, observed.pass_attempts,
                observed.completed_passes, observed.pass_completion_pct) == (1, 1, 2, 1, 50.0)
        unobserved = teams[1041]
        assert unobserved.event_matches == 0
        assert (unobserved.shots, unobserved.pass_attempts, unobserved.completed_passes,
                unobserved.pass_completion_pct) == (None, None, None, None)

        destination = tmp_path / "competition=la_liga" / "season=2015_2016"
        for _ in range(2):
            report = publish_parquet(spark, destination, (("matches", matches, 3), ("events", events, 3)))
            for name, frame in (("matches", matches), ("events", events)):
                assert report[name]["files"] == 1
                assert spark.read.parquet(str(destination / name)).dtypes == frame.dtypes
                assert spark.read.parquet(str(destination / name)).count() == 3
    finally:
        spark.stop()


@pytest.fixture(scope="module")
def history_spark():
    spark = (spark_sql.SparkSession.builder.master("local[2]").appName("history-recovery-tests")
             .config("spark.sql.shuffle.partitions", "2").getOrCreate())
    yield spark
    spark.stop()


def test_history_orders_played_dates_and_mirrors_away_results(history_spark):
    # Shuffled input and a shared date exercise the match-ID tie breaker.
    matches = history_spark.createDataFrame([
        (3, date(2016, 1, 2), 1041, "Sporting", 220, "Real Madrid", 3, 0),
        (2, date(2016, 1, 1), 220, "Real Madrid", 1041, "Sporting", 2, 2),
        (1, date(2016, 1, 1), 220, "Real Madrid", 1041, "Sporting", 5, 1),
    ], "match_id int, date date, home_id int, home string, away_id int, away string, hg int, ag int")
    rows = team_history(matches).orderBy("team_id", "date", "match_id").collect()
    madrid = [r for r in rows if r.team_id == 220]
    other = [r for r in rows if r.team_id == 1041]
    assert [r.match_id for r in madrid] == [1, 2, 3]
    assert [r.result for r in madrid] == ["W", "D", "L"]
    assert [r.points for r in madrid] == [3, 1, 0]
    assert [r.cumulative_points for r in madrid] == [3, 4, 4]
    assert [r.match_number for r in madrid] == [1, 2, 3]
    assert [r.result for r in other] == ["L", "D", "W"]
    assert (madrid[-1].cumulative_goals_for, madrid[-1].cumulative_goals_against,
            madrid[-1].cumulative_goal_difference) == (7, 6, 1)
    for home, away in zip(madrid, other):
        assert home.goals_for == away.goals_against
        assert home.goals_against == away.goals_for
        assert home.goal_difference == -away.goal_difference
        assert home.venue != away.venue
        assert (home.opponent_id, away.opponent_id) == (1041, 220)


def test_parquet_failures_preserve_pair_and_recover_backup(history_spark, tmp_path, monkeypatch):
    destination = tmp_path / "season"
    previous = destination.with_name(".season.previous")
    old = history_spark.range(3)
    new = history_spark.range(10, 14)
    publish_parquet(history_spark, destination, (("matches", old, 3), ("events", old, 3)))

    def assert_old_pair():
        for table in ("matches", "events"):
            assert sorted(r.id for r in history_spark.read.parquet(str(destination / table)).collect()) == [0, 1, 2]

    # A bad second table must not promote the already-prepared first table.
    with pytest.raises(ValueError, match="read-back failed"):
        publish_parquet(history_spark, destination, (("matches", new, 4), ("events", new, 99)))
    assert_old_pair()
    # Simulate interruption after the old season was renamed but before promotion.
    destination.rename(previous)
    with pytest.raises(ValueError, match="read-back failed"):
        publish_parquet(history_spark, destination, (("matches", new, 99),))
    assert_old_pair()
    assert not previous.exists()

    rename = Path.rename

    def fail_promotion(path, target):
        if path.name == "tables" and Path(target) == destination:
            raise OSError("promotion interrupted")
        return rename(path, target)

    with monkeypatch.context() as scoped:
        scoped.setattr(Path, "rename", fail_promotion)
        with pytest.raises(OSError, match="promotion interrupted"):
            publish_parquet(history_spark, destination, (("matches", new, 4), ("events", new, 4)))
    assert_old_pair()
    assert not previous.exists()
    publish_parquet(history_spark, destination, (("matches", new, 4), ("events", new, 4)))
    for table in ("matches", "events"):
        assert sorted(r.id for r in history_spark.read.parquet(str(destination / table)).collect()) == [10, 11, 12, 13]
    assert not previous.exists()


def test_large_parquet_preserves_partitions_and_splits_files(history_spark, tmp_path):
    # One input partition exceeds the file cap, while another is small.
    frame = history_spark.range(MAX_PARQUET_ROWS + 1, numPartitions=1).union(
        history_spark.range(MAX_PARQUET_ROWS + 1, MAX_PARQUET_ROWS + 3, numPartitions=1))
    report = publish_parquet(history_spark, tmp_path / "season", (("events", frame, MAX_PARQUET_ROWS + 3),))
    assert report["events"]["spark_partitions"] == 2
    assert report["events"]["files"] == 3
    for part in (tmp_path / "season/events").glob("*.parquet"):
        assert 0 < history_spark.read.parquet(str(part)).count() <= MAX_PARQUET_ROWS
