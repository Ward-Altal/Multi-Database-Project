"""Live create/read/update/delete probes. Only UUID-tagged probe data is removed."""

import uuid
from stores import Live


def check(db):
    k = "probe-" + uuid.uuid4().hex
    m = db.db.visitors
    try:
        m.insert_one(dict(_id=k, id=k, name="Initial", email=k + "@example.org"))
        assert m.find_one({"_id": k})["name"] == "Initial"
        assert m.update_one({"_id": k}, {"$set": {"name": "Updated"}}).modified_count == 1
        assert m.find_one({"_id": k})["name"] == "Updated"
    finally:
        m.delete_one({"_id": k})
    assert not m.find_one({"_id": k})
    print("MongoDB CRUD passed")
    q = db.graph.run
    try:
        q("CREATE (:Visitor {id:$k,name:'Initial'})", k=k)
        read = "MATCH (v:Visitor {id:$k}) RETURN v.name AS name"
        assert q(read, k=k)[0]["name"] == "Initial"
        q("MATCH (v:Visitor {id:$k}) SET v.name='Updated'", k=k)
        assert q(read, k=k)[0]["name"] == "Updated"
    finally:
        q("MATCH (v:Visitor {id:$k}) DELETE v", k=k)
    assert q(read, k=k) == []
    print("Neo4j CRUD passed")
    r = db.redis
    token = r.create_session(k)
    try:
        assert r.get_session(token)["visitor_id"] == k
        r.update_session(token, language="en")
        assert r.get_session(token)["language"] == "en"
    finally:
        r.destroy_session(token)
    assert r.get_session(token) is None
    print("Redis CRUD passed")
    execute = db.wide.s.execute
    where = " WHERE kind='probe' AND target=%s AND rid=%s"
    try:
        execute("INSERT INTO scores(kind,target,rid,rating) VALUES ('probe',%s,%s,3)", (k, k))
        assert execute("SELECT rating FROM scores" + where, (k, k)).one()["rating"] == 3
        execute("UPDATE scores SET rating=4" + where, (k, k))
        assert execute("SELECT rating FROM scores" + where, (k, k)).one()["rating"] == 4
    finally:
        execute("DELETE FROM scores" + where, (k, k))
    assert execute("SELECT rating FROM scores" + where, (k, k)).one() is None
    print("Cassandra CRUD passed")


if __name__ == "__main__":
    db = Live()
    try:
        check(db)
    finally:
        db.close()
