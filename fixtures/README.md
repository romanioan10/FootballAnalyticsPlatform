## Offline reference data

The compressed snapshot contains original bytes retrieved from hudl/open-data via the GitHub connector. Paths within the ZIP match the raw lake. The full match metadata identifies 380 available fixtures for competition 11, season 27. The first three entries in that metadata order supply the cached events and lineups. The manifest records SHA-256 for each uncompressed file.

The secondary fixture preserves the original-format SP1 CSV from a public historical mirror. It has 380 match rows including final scores, half-time results and bookmaker fields. The direct publisher endpoint was unreachable here, so byte-for-byte equality with its current response remains unverified. In online mode the importer requests SP1.csv from the publisher first. It records the mirror under SP1_15.csv when it falls back. No football-data.org credentials were supplied.

[StatsBomb Open Data and usage terms](https://github.com/hudl/open-data) · [Football-Data 2015/16 publisher download](https://www.football-data.co.uk/mmz4281/1516/SP1.csv) · [Retrieved CSV copy](https://github.com/rsibi/epl-prediction-2017/blob/master/Data/Spain/SP1_15.csv)

Setup runs football.fixture_cache to populate or verify these files locally. The source archive and CSV are ignored by Git and Docker build context. All nine local file blobs matched their pinned GitHub revisions. The private snapshot is already present in this workspace. See the [provider agreement](StatsBomb-LICENSE.pdf), especially section 1.2 on raw data distribution.
