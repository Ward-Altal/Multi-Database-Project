"""Local classroom launcher, with private ports and child processes."""

import json
import shutil, os, socket, subprocess, sys, time, webbrowser
from pathlib import Path
from urllib.request import build_opener, ProxyHandler

# Even on a campus network, loopback checks must stay local.
urlopen = build_opener(ProxyHandler({})).open

ROOT = Path(__file__).resolve().parent
R = ROOT.parent / "LocalRuntime"
STATE = R / "state"
STATE.mkdir(exist_ok=True)
children = {}
ports = {"mongo": 27185, "redis": 6394, "neo": 7699, "cass": 9054, "web": 8787}

cluster = "--cluster" in sys.argv


def up(port, host="127.0.0.1"):
    try:
        with socket.create_connection((host, port), 0.3):
            return True
    except OSError:
        return False


def launch(name, *args):
    print("Starting", name, flush=True)
    with (STATE / (name + ".log")).open("wb") as log:
        children[name] = subprocess.Popen(
            list(map(str, args)), cwd=STATE, stdout=log, stderr=subprocess.STDOUT
        )


def wait(names):
    limit = time.time() + 240
    for name in names:
        while not up(
            ports[name], "127.0.0." + name[-1] if name.startswith("node") else "127.0.0.1"
        ):
            if children[name].poll() is not None or time.time() > limit:
                raise RuntimeError(f"Check {STATE / (name+'.log')}")
            time.sleep(0.5)
        print(name, "is listening.", flush=True)


def main():
    for port in [*ports.values(), 7012, 9064, 7022]:
        if up(port):
            raise RuntimeError(f"Port {port} is in use. Check for another running demo.")
    os.environ.update(
        MONGO_URI="mongodb://127.0.0.1:27185",
        REDIS_URL="redis://127.0.0.1:6394",
        NEO4J_URI="bolt://127.0.0.1:7699",
        NEO4J_PASSWORD="",
        CASSANDRA_PORT="9054",
        CASSANDRA_RF="1",
        CASSANDRA_CL="ONE",
        CASSANDRA_HOSTS="127.0.0.1",
        BIND="127.0.0.1",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    # The portable Java build includes the Microsoft runtime DLLs used by mongod.
    # Change PATH only for this launcher and its children.
    j17 = next(R.glob("jdk-17*/bin/java.exe"))
    os.environ["PATH"] = str(j17.parent) + os.pathsep + os.environ["PATH"]
    (STATE / "mongo").mkdir(exist_ok=True)
    launch(
        "mongo",
        next(R.glob("mongodb*/bin/mongod.exe")),
        "--bind_ip",
        "127.0.0.1",
        "--port",
        27185,
        "--dbpath",
        STATE / "mongo",
        "--wiredTigerCacheSizeGB",
        "0.25",
    )
    launch(
        "redis", R / "redis/redis-server.exe", "--bind", "127.0.0.1", "--port", 6394, "--save", ""
    )
    neo = next(R.glob("neo4j-community-*"))
    conf = STATE / "neo-conf"
    conf.mkdir(exist_ok=True)
    (conf / "neo4j.conf").write_text("""server.default_listen_address=127.0.0.1
server.bolt.listen_address=:7699
server.http.enabled=false
server.memory.heap.initial_size=192m
server.memory.heap.max_size=384m
server.memory.pagecache.size=96m
dbms.security.auth_enabled=false
""")
    os.environ["NEO4J_HOME"] = str(neo)
    launch(
        "neo",
        j17,
        "-Xmx384m",
        "-XX:ActiveProcessorCount=3",
        "-cp",
        neo / "lib/*",
        "org.neo4j.server.CommunityEntryPoint",
        f"--home-dir={neo}",
        f"--config-dir={conf}",
    )
    c = next(R.glob("apache-cassandra-3*"))

    def cassandra(name, folder, conf, port, internal):
        launch(
            name,
            next(R.glob("jdk8*/bin/java.exe")),
            "-XX:ActiveProcessorCount=3",
            "-Xms256m",
            "-Xmx512m",
            "-Dcassandra-foreground=yes",
            f"-Dcassandra.home={c}",
            f"-Dcassandra.storagedir={folder}/data",
            f"-Dcassandra.logdir={folder}/logs",
            f"-Dcassandra.native_transport_port={port}",
            f"-Dcassandra.storage_port={internal}",
            "-Dcassandra.skip_wait_for_gossip_to_settle=0",
            "-Djava.net.preferIPv4Stack=true",
            "-cp",
            f"{conf};{c}/lib/*",
            "org.apache.cassandra.service.CassandraDaemon",
        )

    if not cluster:
        cassandra("cass", c, c / "conf", 9054, 7012)
        wait(["mongo", "redis", "neo", "cass"])
    else:
        os.environ.update(
            CASSANDRA_RF="3",
            CASSANDRA_CL="QUORUM",
            CASSANDRA_PORT="9064",
            CASSANDRA_HOSTS="127.0.0.1,127.0.0.2,127.0.0.3",
        )
        for i in (1, 2, 3):
            name = f"node{i}"
            folder = STATE / name
            cfg = folder / "conf"
            if not cfg.exists():
                shutil.copytree(c / "conf", cfg)
            settings = (c / "conf/cassandra.yaml").read_text(encoding="utf8")
            for k, v in [
                ("Test Cluster", "MasarLab"),
                ("num_tokens: 256", "num_tokens: 32"),
                ("listen_address: localhost", f"listen_address: 127.0.0.{i}"),
                ("rpc_address: localhost", f"rpc_address: 127.0.0.{i}"),
                ("storage_port: 7000", "storage_port: 7022"),
                ("native_transport_port: 9042", "native_transport_port: 9064"),
            ]:
                settings = settings.replace(k, v)
            (cfg / "cassandra.yaml").write_text(settings, encoding="utf8")
            ports[name] = 9064
            cassandra(name, folder, cfg, 9064, 7022)
            wait([name])
            time.sleep(5)
        wait(["mongo", "redis", "neo"])
        from cassandra.cluster import Cluster

        probe = Cluster(["127.0.0.1"], port=9064)
        try:
            session = probe.connect()
            peers = list(session.execute("SELECT peer FROM system.peers"))
            if len(peers) != 2:
                raise RuntimeError("The ring is still joining. Check the node logs.")
            print("Cassandra ring ready on 127.0.0.1, .2 and .3. RF 3, QUORUM.", flush=True)
        finally:
            probe.shutdown()
    print("Loading sample records. Please wait...", flush=True)
    time.sleep(4)
    if "--crud" in sys.argv:
        from stores import Live
        from crud import check

        db = Live()
        try:
            check(db)
        finally:
            db.close()
        return
    launch("web", sys.executable, ROOT / "app.py", "--live", "--port", 8787)
    wait(["web"])
    url = "http://127.0.0.1:8787/"
    with urlopen(url + "health", timeout=180) as r:
        if not json.load(r).get("live"):
            raise RuntimeError("The server did not report live mode.")
        print("Masar is ready at", url, flush=True)
    if "--check" in sys.argv:
        print(json.load(urlopen(url + "api/site/s02"))["metrics"], flush=True)
        if cluster and "--outage-test" in sys.argv:
            children["node3"].terminate()
            children["node3"].wait(timeout=15)
            time.sleep(15)
            print(
                "Node 3 stopped. Quorum read",
                json.load(urlopen(url + "api/site/s02"))["metrics"],
                flush=True,
            )
        return
    if not webbrowser.open(url):
        print("Open this address in your browser:", url)
    input("Keep this window open. Press ENTER here to stop Masar and its databases.\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        print(f"Could not start Masar: {exc}", file=sys.stderr)
        print(f"See the service logs in {STATE}", file=sys.stderr)
        sys.exit(1)
    finally:
        if children:
            print("Stopping local services. Please wait...", flush=True)
        for name, process in reversed(list(children.items())):
            if process.poll() is None:
                if name == "mongo":
                    from pymongo import MongoClient

                    try:
                        MongoClient(
                            os.environ["MONGO_URI"], serverSelectionTimeoutMS=1000
                        ).admin.command("shutdown")
                    except Exception:
                        pass
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    process.wait(timeout=15)
