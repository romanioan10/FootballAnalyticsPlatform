import pytest

spark_sql = pytest.importorskip("pyspark.sql")

from football.batch import publish_parquet, team_metrics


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
