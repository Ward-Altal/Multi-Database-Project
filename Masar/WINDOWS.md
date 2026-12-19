# Windows setup and troubleshooting

The entry point is **Start Live.cmd** at the top of the repository. It first checks for a local Python interpreter. A clean checkout uses the Windows copy of curl to fetch the Python 3.12.10 embedded x64 ZIP. Windows PowerShell verifies its SHA-256 and extracts it with the .NET ZIP library.

The portable interpreter runs `setup_windows.py`. The installer uses only standard Python modules and Windows curl. The [lock file](windows-lock.json) records the URL, byte count and SHA-256 digest for each archive and Python wheel. Every new download is verified before extraction. Packages are staged in `LocalRuntime/downloads`. The installer skips existing compatible classroom folders and installs only missing dependencies. If a partial download cannot resume, setup tries again from the beginning. No global PATH changes, system services, pip or elevated installers are required by these scripts.

| Portable package | Download source | What runs locally |
|---|---|---|
| Python 3.12.10 | python.org | Application and launchers |
| MongoDB Community 7.0.28 | fastdl.mongodb.org | mongod, excluding debug symbols and the router |
| Neo4j Community 5.26.20 | dist.neo4j.org | Java 17 server |
| Apache Cassandra 3.11.19 | archive.apache.org | Java 8 server |
| Redis 5.0.14.1 | tporadowski/redis GitHub release | Community Windows build |
| Eclipse Temurin 8u472 and 17.0.17 | Adoptium GitHub releases | Portable Java runtimes |
| Python drivers and dependencies | files.pythonhosted.org | Windows x64 wheels listed in the lock file |

Older Redis and Cassandra builds support the native Windows classroom setup. Keep them on loopback for test data only. Use maintained deployment packages and proper authentication for a public service. Each dependency retains its own license.

## Checks

Run these individually from the repository root in PowerShell with any other Masar instance stopped.

```powershell
& ".\Start Live.cmd" --check
& ".\Start Live.cmd" --crud
& ".\LocalRuntime\python\python.exe" -B -m unittest discover -s Masar
```

The first command uses the normal installer, waits for the live API, retrieves Hisham’s Palace statistics and stops the demo. The second checks temporary records in each database. The last runs the application logic tests. Running the site check records a page view without adding a visit.

## Ports and storage

The web server uses 8787. MongoDB listens on 27185, Redis on 6394, Neo4j on 7699 and Cassandra on 9054. The optional cluster uses 9064 on three loopback addresses. The launcher reserves 7012 and 7022 for Cassandra internode communication. Rehearsal uses 8788. The website opens only when its health endpoint confirms live mode.

The console shows which component is starting. If startup fails, read the last lines in `LocalRuntime/state/mongo.log`, `redis.log`, `neo.log`, `cass.log` or `web.log`. For the cluster, look for node1.log through node3.log. Neo4j also writes to its own logs folder. Re-extract a clean checkout alongside the original if an install is damaged. Preserve the original runtime if you need its bookings. Keep LocalRuntime out of version control.
