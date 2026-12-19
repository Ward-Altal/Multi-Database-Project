# Reproducing the classroom checks

The original Windows classroom setup used MongoDB 7.0.14, Neo4j Community 5.26.0, Redis 5.0.14.1 for Windows and Cassandra 3.11.19. The automatic installer uses the versions in [the Windows lock file](windows-lock.json). Both setups use local processes with separate ports. The Docker recipe uses newer Redis and Cassandra images and needs its own check on a Docker host.

| Check | Observed on the local Windows test |
|---|---|
| Fresh installation from the Windows launcher | Downloaded and verified the dependencies, loaded the four local databases and returned 110 visits from /api/site/s02 without Docker. |
| Live site query at s02 | 110 visits, 109 with a known lead, 13.5 mean lead days and 4.50 average site rating |
| Restart and rebuild projections | Still 110 visits |
| Browser test on separate live data | Request, confirm, complete, submit a five-star site review, then fetch 111 visits and a 4.67 average. Cancel a stay and open analytics. |
| Browser layout | Desktop at 1360 pixels wide and mobile at 390 pixels wide |
| Each DBMS | The isolated CRUD probes in crud.py passed |
| Logic | Seven tests passed in test_masar.py |
| Three-node lab | The app read 110 visits and a 4.50 rating before and after one Cassandra process stopped. RF 3, QUORUM, same physical computer. |

## Optional Windows cluster experiment

Stop all other Masar launchers, then double-click Test Cluster.cmd in the repository root. The script starts Cassandra at 127.0.0.1, 127.0.0.2 and 127.0.0.3 on port 9064. It checks for two other peers, starts the API, reads the site, terminates only the third child node, waits 15 seconds, and repeats the site request. Compare the printed dictionaries. A successful request after the stop demonstrates a quorum read. It does not measure durability during power loss or isolate three physical failure domains.

Start Cluster.cmd uses the same topology for interactive operation. Start Live.cmd instead uses one Cassandra process at port 9054. Both share the Windows demo MongoDB and Neo4j stores and project completed bookings on startup. The machine-specific binaries and saved state remain outside Git. A fresh checkout downloads its own local runtime on first use.
