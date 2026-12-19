"""Portable Windows installation for Masar. No pip, services or system PATH changes."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parent / "LocalRuntime"
CACHE = RUNTIME / "downloads"
CURL = Path(os.environ["SystemRoot"]) / "System32" / "curl.exe"
LOCK = json.loads((HERE / "windows-lock.json").read_text(encoding="utf-8"))
# Patterns also recognize the full JDKs and server versions in the original classroom copy.
TOOLS = {
    "mongo": ("MongoDB", "mongodb*/bin/mongod.exe"),
    "neo": ("Neo4j", "neo4j-community-*/lib/neo4j-server-*.jar"),
    "java17": ("Java 17 for Neo4j", "jdk-17*/bin/java.exe"),
    "java8": ("Java 8 for Cassandra", "jdk8*/bin/java.exe"),
    "redis": ("Redis", "redis/redis-server.exe"),
    "cassandra": ("Cassandra", "apache-cassandra-3*/lib/apache-cassandra-*.jar"),
}
CHECK = "from cassandra.cluster import Cluster; import pymongo, neo4j, redis, dns, pytz"


_output = threading.Lock()


def announce(message):
    with _output:
        print(message, flush=True)


def verified(path, item):
    if not path.is_file() or path.stat().st_size != item["bytes"]:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == item["sha256"]


def download(key, item):
    """Cache partial downloads and restart cleanly if the server cannot resume."""
    path = CACHE / (key + ".part")
    if verified(path, item):
        return path
    for attempt in range(2):
        size = path.stat().st_size if path.exists() else 0
        resume = not attempt and 0 < size < item["bytes"]
        if size and not resume:
            path.unlink()
        cmd = [str(CURL), "--fail", "--silent", "--show-error", "--location",
               "--proto", "=https", "--retry", "3", "--connect-timeout", "30",
               "--speed-limit", "1024", "--speed-time", "90"]
        if resume:
            cmd += ["--continue-at", "-"]
        cmd += ["--output", str(path), item["url"]]
        with subprocess.Popen(cmd) as result:
            while result.poll() is None:
                try:
                    result.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    if path.exists() and key in TOOLS:
                        fraction = path.stat().st_size / item["bytes"]
                        announce(f"  {TOOLS[key][0]}: {fraction:.0%} downloaded")
        if result.returncode:
            if resume and result.returncode in (22, 33, 36):
                continue
            raise RuntimeError(f"Download failed for {key}. Check access to {item['url']}")
        if verified(path, item):
            return path
        announce(f"  {key} did not match the expected SHA-256. Retrying from the start.")
    raise RuntimeError(f"Integrity check failed for {key}. Nothing from this archive was run.")


def install_tool(key):
    label, pattern = TOOLS[key]
    item = LOCK["archives"][key]
    announce(f"  Downloading {label} ({item['bytes'] / 1e6:.1f} MB)...")
    path = download(key, item)
    announce(f"  Verified {label}. Extracting...")
    # A package becomes visible to the launcher only after extraction finishes.
    with tempfile.TemporaryDirectory(dir=CACHE, prefix=key + "-") as temp:
        stage = Path(temp)
        if key == "cassandra":
            with tarfile.open(path, "r:gz") as archive:
                archive.extractall(stage, filter="data")
        else:
            dest = stage / "redis" if key == "redis" else stage
            with zipfile.ZipFile(path) as archive:
                for entry in archive.infolist():
                    # MongoDB's symbols and optional router account for most of the extracted size.
                    if key == "mongo" and "/bin/" in entry.filename and not entry.filename.endswith("/mongod.exe"):
                        continue
                    if key == "redis" and entry.filename.lower().endswith(".pdb"):
                        continue
                    archive.extract(entry, dest)
        marker = next(stage.glob(pattern), None)
        if not marker:
            raise RuntimeError(f"Unexpected {label} archive contents.")
        name = marker.relative_to(stage).parts[0]
        target = RUNTIME / name
        if target.exists():
            raise RuntimeError(f"Incomplete {label} folder at {target}. Move it aside before retrying.")
        (stage / name).rename(target)
    path.unlink()
    announce(f"  {label} ready.")


def drivers_ok():
    return subprocess.run(
        [sys.executable, "-B", "-c", CHECK],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode == 0


def install_drivers():
    announce("  Downloading pinned Python database drivers...")
    site = RUNTIME / "python/Lib/site-packages"
    site.mkdir(parents=True, exist_ok=True)
    # These pinned Windows/Python 3.12 wheels use the standard site-packages layout.
    for name, item in LOCK["wheels"].items():
        path = download(name, item)
        with zipfile.ZipFile(path) as whl:
            if any(".data/" in n for n in whl.namelist()):
                raise RuntimeError(f"Unsupported wheel layout in {name}.")
            whl.extractall(site)
        path.unlink()
    if not drivers_ok():
        raise RuntimeError("Could not import the Python drivers. Check the local Python folder.")
    announce("  Python drivers ready.")


def main():
    import msvcrt
    CACHE.mkdir(exist_ok=True)
    with (CACHE / "setup.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError("Another setup is running in this folder.") from None
        missing = [
            key for key, (_, pattern) in TOOLS.items() if not next(RUNTIME.glob(pattern), None)
        ]
        need_drivers = not drivers_ok()
        print("[2/3] Checking local dependencies...")
        if not missing and not need_drivers:
            announce("  All dependencies are already installed. No downloads required.")
            return
        if not CURL.exists():
            raise RuntimeError("This Windows installation is missing curl.exe.")
        if missing and shutil.disk_usage(RUNTIME).free < 2 * 1024**3:
            raise RuntimeError("Free at least 2 GB of disk space before continuing.")
        with ThreadPoolExecutor(max_workers=3) as pool:
            tasks = [pool.submit(install_tool, key) for key in missing]
            if need_drivers:
                tasks.append(pool.submit(install_drivers))
            for task in tasks:
                task.result()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, zipfile.BadZipFile, tarfile.TarError) as exc:
        sys.exit(f"Setup error: {exc}")
