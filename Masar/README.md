# Masar · مسار

A Palestinian heritage tourism prototype for a four-person NoSQL course project. One Python service combines MongoDB, Neo4j, Redis and Apache Cassandra. The interface runs in a browser and uses local assets. All people, bookings and statistics are demonstration data.

## Run it

**Windows classroom copy.** In the supplied Finale folder, double-click **Start Live.cmd**. Allow a minute or two and keep the terminal open. The browser opens [Masar](http://127.0.0.1:8787). Press Enter in that terminal to stop the demo before switching modes. This option requires the adjacent LocalRuntime folder on the classroom PC. The portable runtimes and database files stay outside Git.

**From the repository on another machine.** Install Git and Docker with Compose v2 and Linux container support. Allow about 6 GB for Docker, more for the cluster. To extract the offline Git attachment, run `git clone Masar.bundle Masar` and then `cd Masar`. If you already have the source, open the directory containing compose.yaml. Run the following commands there.

```sh
docker compose up --build -d
docker compose ps
docker compose logs -f app
```

The first run downloads images, waits for health checks and loads the sample. When the log says Masar is ready, open [localhost port 8080](http://127.0.0.1:8080). Ctrl+C exits the log viewer. Run `docker compose down` to stop. Named volumes preserve records. Use a different Compose project name with `-p` for a fresh dataset. Stop the previous project first to free port 8080.

**No installations for a rehearsal with Python 3.11 or 3.12.** Run `python app.py --rehearse --open` or double-click Rehearsal.cmd in the classroom copy. The latter uses port 8788. This mode holds sample data in memory, simulates reads and resets on exit. Its banner identifies the simulation. Use live mode for assessment.

## Try the demo

1. Start at Hisham’s Palace in Jericho. Open **Behind the page** and repeat the query. The listing should show HIT. Views increase independently of visits.
2. Choose **Sign in**, then **Use demo visitor · Sara**, or create an account with a test address. Inspect suggested places and guide details.
3. Request a tour for today. In **My bookings**, confirm and complete the request. Submit a site review and a separate guide review.
4. Follow **View site**. There should be one additional visit. Book an overnight stay and cancel it or complete and review it. Stays do not increase heritage site visits.
5. Open **Analytics**. Compare recorded visits with Redis page views. See [the timed guide](DEMO.md) and [verification notes](VERIFICATION.md) for speaker handoffs and questions.

## Architecture and ownership

```mermaid
flowchart LR
  A[Browser] -->|HTTP JSON| P[Python application]
  P -->|Profiles, booking status and reviews| M[(MongoDB)]
  P -->|Coverage, nearby sites and interests| G[(Neo4j)]
  P -->|Visits and scores| C[(Cassandra)]
  P -->|Sessions, listings and views| R[(Redis)]
```

The API is the only writer. The four databases have no cross-store foreign keys or distributed transaction. A site request uses Redis for the site and tours, MongoDB on a cache miss and for reviews and local houses, Neo4j for nearby sites and covering guides, and Cassandra for visits, mean lead time and scores. Related IDs connect these results. GET /api/site/s02 includes the actual cache outcomes, elapsed server time and live flag.

| Access pattern | Model, key and operation | Alternative considered |
|---|---|---|
| Profiles, stays, tours and status changes | MongoDB embeds language, service and photo metadata arrays. A guarded update matches ID and current status. A review aggregation sorts and uses $facet for count and top four. | A single PostgreSQL schema would simplify administration and transactions. We chose documents for differently shaped bookings and embedded profiles. |
| Nearby sites and recommendations | Neo4j unique IDs, LOCATED_IN, NEAR, COVERS, VISITED, INTERESTED_IN, TAGGED, BOOKED_TOUR_WITH and STAYED_AT. Count shared interests, keep 20 peers, exclude seen sites and rank the rest by distinct visitors. | Embedding the network in documents would require maintaining several adjacency lists and more client-side reads. |
| Monthly demand and ratings | Cassandra visits_by_site partitions by (site,ym). visits_by_month partitions by ym. Scores partition by (kind,target). Prepared reads run concurrently and Python combines buckets. | MongoDB aggregation would be simpler at this scale. Separate wide-column partitions illustrate query-driven storage for growing event streams. |
| Sessions and repeat requests | Redis hashes with sliding expiration, JSON strings for listings and sorted sets for views. ZUNIONSTORE combines the last seven daily keys. | In-process dictionaries lose shared sessions across workers. Memcached lacks the native sorted-set ranking used here. |

## Integration decisions

- **MongoDB**. data/mongo.json contains the original Arabic fixture and operation list extracted from data.js. catalog.py replays the sample outcomes. app.py ports the date checks, owner checks, status rules and review types from main.js. stores.py applies the compound indexes and aggregation. Unique visitor email, unique booking plus review type, tours by site and price, bookings by visitor and status, and reviews by kind, target, rating descending and ID trade extra write cost for fewer examined records.
- **Neo4j**. The CSV files come from the graph Python package. graph.py adapts both the loader and Cypher queries. data/original.cypher preserves the independent source for comparison. Do not load it into the integrated graph because its IDs belong to the original namespace.
- **Cassandra and Redis**. sample_data.py, analytics_logic.py, redis_store.py and config.py come from Part 3. A deterministic 2025 simulation uses seed 42 and base 3. We retain generated visit events and use actual written review fixtures for satisfaction, excluding unrelated generated ratings. wide.py replaces additive counters with deterministic rows so retrying a completion cannot add to the count twice. The Redis tour key suffix is a site ID in Masar.
- **Canonical IDs**. MongoDB sites 1, 2, 3 and 4 map to s02, s03, s01 and s06. The graph IDs s1 through s12 map in order to s01, s08, s13, s07, s09, s06, s14, s03, s02, s05, s15 and s04. Three graph-only places extend the analytics catalog. The ID maps live in catalog.py. Prefixes distinguish similarly named people from different sources. There are 15 sites, 15 guides, 41 tours, 7 guesthouses and 310 seeded visitor profiles. Added descriptions, prices, tours, metadata and approximate coordinates are classroom fixtures. Distance is straight-line, never a routing estimate.
- **Historical scope**. The initial 1,145 visits comprise 1,125 simulated 2025 visits, 17 independent 2026 graph visits with unknown lead time, and three completed MongoDB tours. Independent past graph stays and tour links are context for the network. They do not create additional site events. Season totals use Dec–Feb, Mar–May, Jun–Aug and Sep–Nov. Weekday averages use dates with observations. Lead time uses start minus booking date, excluding unknowns. Scores use written reviews by target. Page views, stays and cancellations are separate from visits.

## Consistency and scale

MongoDB owns profiles, bookings and submitted reviews. A request can be confirmed or cancelled. A confirmed booking can be completed or cancelled. Terminal records stay terminal. An untrusted client cannot review another visitor’s booking. The local demo lets the visitor simulate provider actions and fast-forward scheduled dates. It has no inventory locking, payment or real provider authorization. Profile photos are metadata only.

The service updates MongoDB before projecting graph edges and Cassandra rows. Startup replays source records with stable booking and review IDs. This repairs missed writes and preserves user changes. It does not remove arbitrary stale records. If a request is interrupted, check My bookings before resubmitting. Redis caches the static site for 300 seconds and tours for 120 seconds plus up to 10% jitter. Statistics and reviews bypass that cache. Sessions expire after 30 idle minutes. If Redis fails, sessions and page reads can be unavailable. The app never silently switches to rehearsal.

This server serializes operations for a class demo. At production scale, use worker processes, a durable outbox with retry monitoring, and separate roles. Use MongoDB replication and shard by access pattern, add Neo4j read replicas and a point index for proximity, split hot Cassandra month partitions by day or hash bucket, and precompute old monthly totals. Redis replicas can reduce downtime. The current code reads every relevant event, so costs grow with history.

## Tests and cluster bonus

```sh
python -m unittest -v
docker compose exec app python crud.py
```

The first command runs dependency-free tests. The second runs a real create, read, update and delete cycle on each store using isolated probe keys. It also replays the normal seed and clears static listing caches. Run before the demo. For the Windows live launcher, from Finale in PowerShell use `.\LocalRuntime\python\python.exe .\Masar\windows.py --crud` while the regular demo is stopped.

For three Cassandra nodes, stop the single-node stack first. Windows users with the supplied local runtime can launch **Start Cluster.cmd**. For Docker use a distinct project and its own volumes.

```sh
docker compose -p masar3 -f compose.yaml -f cluster.yaml up --build -d
docker compose -p masar3 -f compose.yaml -f cluster.yaml exec cass nodetool status
docker compose -p masar3 -f compose.yaml -f cluster.yaml exec cass cqlsh -e "DESCRIBE KEYSPACE masar_3"
docker compose -p masar3 -f compose.yaml -f cluster.yaml stop cass3
```

Wait for three UN nodes before the outage test. After stopping cass3, wait for failure detection, refresh the site and compare its counts. Restore with `docker compose -p masar3 -f compose.yaml -f cluster.yaml start cass3`. Stop with the same project and files followed by `down`. The three nodes share a host. This demonstrates a process failure, not independent hardware failure.

The single-node configuration uses RF 1 and ONE. The optional ring uses RF 3 and QUORUM. Two responses are required. Under a split, the minority cannot satisfy quorum, illustrating the CAP availability cost. Under normal operation, waiting for two responses can cost latency compared with ONE, the other PACELC trade-off. Quorum overlap does not make a cross-database transaction. SimpleStrategy is for this local lab. A multi-datacenter design needs topology-aware replication.

## Files and references

- app.py implements the HTTP API and booking rules. web/ contains the UI. stores.py has live and rehearsal adapters. catalog.py and data/ define fixtures. graph.py, wide.py and redis_store.py contain native queries. crud.py and test_masar.py contain checks.
- Live installations can use Python 3.11, `pip install -r requirements.txt`, and `python app.py --live` with dedicated local databases. Configure MONGO_URI, NEO4J_URI, NEO4J_PASSWORD, REDIS_URL, CASSANDRA_HOSTS, CASSANDRA_PORT and CASSANDRA_RF. Use isolated test services only. The Compose network exposes only the local web port. The portable Windows copy uses loopback and disposable demo services without database authentication. Do not use real passwords or personal data.
- [MongoDB atomic operations](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/), [Neo4j spatial functions](https://neo4j.com/docs/cypher-manual/current/functions/spatial/), [Redis sorted-set union](https://redis.io/docs/latest/commands/zunionstore/), [Cassandra replication and consistency](https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html), [Abadi on PACELC](https://www.cs.umd.edu/~abadi/papers/abadi-pacelc.pdf).
- The illustration is conceptual. See [art credits and prompt](ART.md).
