# Masar · Palestine heritage tourism

Masar combines MongoDB, Neo4j, Cassandra and Redis in one Python web app. Explore a heritage site, book a tour or stay, submit reviews and see how a completed tour affects the analytics.

## Windows 10 or 11 x64 · double-click to run

1. Choose **Code → Download ZIP** on GitHub. Right-click the downloaded ZIP and choose **Extract All**. Use a short, writable local path, for example `C:\Masar`.
2. Open the extracted project folder and double-click **Start Live.cmd**. If Explorer hides extensions, look for **Start Live** of type Windows Command Script.
3. Leave the terminal open. The first launch downloads about **895 MB** and needs several minutes. It checks each download, starts the four databases and loads the sample data. Allow **4 GB of free disk space**. Use a modern x64 PC with at least 8 GB of RAM and AVX support for MongoDB.
4. The browser opens [Masar](http://127.0.0.1:8787). Choose **Sign in**, then **Use demo visitor · Sara**. Open **Behind the page** to confirm that four databases are live.
5. To stop the demo, press **Enter** in the launcher window and wait for shutdown. To run it again, double-click **Start Live.cmd** in the same folder.

No Docker, Python, Java or database preinstallation is needed. Setup uses Windows PowerShell and Windows curl. It runs portable programs under `LocalRuntime` without installing system services. Keep that folder with the project. Subsequent runs reuse its local data and installed dependencies. A separate copy of the project has its own data.

### If startup stops

- If a download fails, check the internet connection and run the same file again. Setup reuses completed packages, attempts to resume partial downloads and checks SHA-256 digests before extraction. A repeated verification failure means the file or URL needs investigation.
- If a port is busy, close the other Masar launcher and let it finish. If the browser does not open, wait for the ready message and visit [127.0.0.1:8787](http://127.0.0.1:8787).
- For long path or permission errors, extract a fresh copy to a shorter writable path. Check `LocalRuntime\state\` for logs. Moving or deleting the runtime can disconnect you from saved demo bookings.
- On managed computers, ask the administrator if downloaded programs are blocked. These unauthenticated, loopback-only services are for local classroom data. Do not expose them to a network or use real credentials.

### Other launchers

- **Rehearsal.cmd** uses temporary in-memory data on port 8788. A first run downloads only portable Python. Changes disappear on exit.
- **Start Cluster.cmd** runs three local Cassandra processes. **Test Cluster.cmd** checks the site before and after stopping one node. Close the regular demo first. Allow several extra minutes and more memory for the cluster.

[How setup works](Masar/WINDOWS.md) · [Timed demo guide](Masar/DEMO.md) · [Architecture, queries and tests](Masar/README.md)

## Other platforms or Docker

With Docker and Compose v2 running, open a terminal in the repository root.

```sh
cd Masar
docker compose up --build -d
docker compose logs -f app
```

Once the app is ready, open [Masar on port 8080](http://localhost:8080). Press Ctrl+C to leave the logs. Run `docker compose down` from the same directory to stop the services.

For an in-memory rehearsal with Python 3.11 or 3.12, run `python Masar/app.py --rehearse --open` from the repository root.
