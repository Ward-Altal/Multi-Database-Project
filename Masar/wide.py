"""Query-specific Cassandra partitions. Rewriting an event ID never increments a counter."""

import config
from cassandra import ConsistencyLevel
from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
from cassandra.concurrent import execute_concurrent_with_args
from cassandra.query import dict_factory


class Wide:
    def __init__(self):
        self.cluster = Cluster(
            config.CASSANDRA_HOSTS,
            port=config.CASSANDRA_PORT,
            execution_profiles={
                EXEC_PROFILE_DEFAULT: ExecutionProfile(
                    consistency_level=getattr(ConsistencyLevel, config.CASSANDRA_CL),
                    row_factory=dict_factory,
                )
            },
        )
        s = self.s = self.cluster.connect()
        rf = config.CASSANDRA_RF
        ks = "masar_" + str(rf)
        s.execute(
            "CREATE KEYSPACE IF NOT EXISTS "
            + ks
            + " WITH replication = "
            + "{'class':'SimpleStrategy','replication_factor':"
            + str(rf)
            + "}"
        )
        s.set_keyspace(ks)
        self.writes = []
        for table, key in [
            ("visits_by_site", "((site,ym),day_iso,eid)"),
            ("visits_by_month", "((ym),day_iso,site,eid)"),
        ]:
            s.execute(
                f"""CREATE TABLE IF NOT EXISTS {table} (site text, ym text, day_iso text, eid text,
                      visitor text, guide text, lead int, PRIMARY KEY {key})"""
            )
            self.writes.append(
                s.prepare(
                    f"INSERT INTO {table} (site,ym,day_iso,eid,visitor,guide,lead) VALUES (?,?,?,?,?,?,?)"
                )
            )
        s.execute("CREATE TABLE IF NOT EXISTS months (scope text,ym text,PRIMARY KEY(scope,ym))")
        s.execute("""CREATE TABLE IF NOT EXISTS scores (kind text,target text,rid text,rating int,
                     PRIMARY KEY ((kind,target),rid))""")
        self.by_site = s.prepare(
            "SELECT site,day_iso,lead FROM visits_by_site WHERE site=? AND ym=?"
        )
        self.by_month = s.prepare("SELECT site,day_iso,lead FROM visits_by_month WHERE ym=?")
        self.score = s.prepare("INSERT INTO scores (kind,target,rid,rating) VALUES (?,?,?,?)")
        self.avg = s.prepare(
            "SELECT avg(cast(rating AS double)) AS mean_score, count(*) AS n FROM scores WHERE kind=? AND target=?"
        )

    def visits(self, events):
        args = [
            (
                e["site"],
                e["day"][:7],
                e["day"],
                e["id"],
                e["visitor"],
                e.get("guide"),
                e.get("lead"),
            )
            for e in events
        ]
        for stmt in self.writes:
            execute_concurrent_with_args(self.s, stmt, args, concurrency=24)
        for m in {a[1] for a in args}:
            self.s.execute("INSERT INTO months (scope,ym) VALUES ('all',%s)", (m,))

    def ratings(self, items):
        for r in items:
            self.s.execute(self.score, (r["kind"], r["target"], r["id"], r["rating"]))

    def events(self, sid=None):
        months = [r["ym"] for r in self.s.execute("SELECT ym FROM months WHERE scope='all'")]
        stmt = self.by_site if sid else self.by_month
        inputs = [(sid, m) if sid else (m,) for m in months]
        return [
            dict(site=x["site"], day=x["day_iso"], lead=x["lead"])
            for _, rs in execute_concurrent_with_args(self.s, stmt, inputs)
            for x in rs
        ]

    def averages(self, kind, keys):
        inputs = [(kind, k) for k in keys]
        results = execute_concurrent_with_args(self.s, self.avg, inputs)
        return {
            k: round(r["mean_score"], 2) if r["n"] else None
            for (_, k), (_, rs) in zip(inputs, results)
            for r in rs
        }
