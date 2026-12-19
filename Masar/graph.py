"""Adapted from the supplied Python graph loader, queries.py and heritage_neo4j.cypher."""

from catalog import rows

RECOMMEND = """
MATCH (me:Visitor {id:$visitor})-[:INTERESTED_IN]->(i:Interest)<-[:INTERESTED_IN]-(other:Visitor)
WHERE me <> other
WITH me, other, count(DISTINCT i) AS common
ORDER BY common DESC, other.id LIMIT 20
MATCH (other)-[:VISITED]->(s:Site)
WHERE NOT (me)-[:VISITED]->(s) AND s.id <> $site
RETURN s.id AS id, count(DISTINCT other) AS peers
ORDER BY peers DESC, id LIMIT 3
"""


class Graph:
    def __init__(self, uri, password):
        from neo4j import GraphDatabase

        self.driver = GraphDatabase.driver(uri, auth=("neo4j", password) if password else None)
        self.driver.verify_connectivity()

    def run(self, statement, **params):
        with self.driver.session(database="neo4j") as s:
            return s.run(statement, params).data()

    def setup(self, data, events):
        for label in ("Site", "City", "Visitor", "Guide", "Guesthouse", "Interest"):
            key = "name" if label in ("Interest", "City") else "id"
            self.run(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.{key} IS UNIQUE")
        self.run(
            """UNWIND $items AS x MERGE (s:Site {id:x.id})
            SET s.name=x.name, s.location=point({latitude:x.lat,longitude:x.lon})
            MERGE (c:City {name:x.city}) MERGE (s)-[:LOCATED_IN]->(c)
            WITH s,x UNWIND x.tags AS tag MERGE (t:Interest {name:tag}) MERGE (s)-[:TAGGED]->(t)""",
            items=list(data["sites"].values()),
        )
        self.run("""MATCH (a:Site),(b:Site)
            WHERE a.id < b.id AND point.distance(a.location,b.location) < 20000
            MERGE (a)-[r:NEAR]->(b)
            SET r.distance_km=round(point.distance(a.location,b.location)/1000.0,1)""")
        self.run(
            """UNWIND $items AS x MERGE (g:Guide {id:x.id}) SET g.name=x.name
            MERGE (c:City {name:x.city}) MERGE (g)-[:BASED_IN]->(c)
            WITH x,g UNWIND x.covers AS sid MATCH (s:Site {id:sid}) MERGE (g)-[:COVERS]->(s)""",
            items=list(data["guides"].values()),
        )
        self.run(
            """UNWIND $items AS x MERGE (h:Guesthouse {id:x.id}) SET h.name=x.name
            MERGE (c:City {name:x.city}) MERGE (h)-[:LOCATED_IN]->(c)""",
            items=list(data["houses"].values()),
        )
        self.people(data["visitors"].values())
        self.visits(events)
        for i, x in enumerate(rows("tours")):
            self.booking(
                dict(
                    id="nt" + str(i),
                    visitor=x["visitor_id"],
                    guide="n" + x["guide_id"],
                    start=x["date"],
                    status=x["status"],
                )
            )
        for i, x in enumerate(rows("stays")):
            self.booking(
                dict(
                    id="ns" + str(i),
                    visitor=x["visitor_id"],
                    house=x["guesthouse_id"],
                    start=x["date"],
                    status="completed",
                )
            )
        for b in data["bookings"].values():
            self.booking(b)

    def people(self, items):
        self.run(
            """UNWIND $items AS x MERGE (v:Visitor {id:x.id}) SET v.name=x.name
            WITH x,v UNWIND x.interests AS name MERGE (i:Interest {name:name})
            MERGE (v)-[:INTERESTED_IN]->(i)""",
            items=[dict(id=x["id"], name=x["name"], interests=x["interests"]) for x in items],
        )

    def visits(self, events):
        self.run(
            """UNWIND $items AS e MATCH (v:Visitor {id:e.visitor}),(s:Site {id:e.site})
            MERGE (v)-[r:VISITED {event:e.id}]->(s) SET r.date=date(e.day),r.rating=e.rating""",
            items=events,
        )

    def booking(self, b):
        if "guide" in b:
            self.run(
                """MATCH (v:Visitor {id:$v}),(g:Guide {id:$g})
                MERGE (v)-[r:BOOKED_TOUR_WITH {booking:$id}]->(g) SET r.status=$status, r.date=date($day)""",
                v=b["visitor"],
                g=b["guide"],
                id=b["id"],
                day=b["start"],
                status=b["status"],
            )
        elif b["status"] == "completed":
            self.run(
                """MATCH (v:Visitor {id:$v}),(h:Guesthouse {id:$h})
                MERGE (v)-[r:STAYED_AT {booking:$id}]->(h) SET r.date=date($day)""",
                v=b["visitor"],
                h=b["house"],
                id=b["id"],
                day=b["start"],
            )

    def related(self, sid, uid):
        nearby = self.run(
            """MATCH (:Site {id:$site})-[r:NEAR]-(s:Site)
            RETURN s.id AS id,r.distance_km AS km ORDER BY km,id LIMIT 4""",
            site=sid,
        )
        guides = self.run(
            """MATCH (g:Guide)-[:COVERS]->(:Site {id:$site})
            RETURN g.id AS id ORDER BY id""",
            site=sid,
        )
        return dict(
            nearby=nearby,
            guides=[g["id"] for g in guides],
            recommended=self.run(RECOMMEND, visitor=uid, site=sid) if uid else [],
        )
