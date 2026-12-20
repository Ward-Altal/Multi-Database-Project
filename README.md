# Run Masar on a new Windows PC

Masar is a web app for exploring Palestinian heritage sites, booking tours and stays, and reviewing visits. The live demo runs MongoDB, Neo4j, Cassandra and Redis on your computer.

**Quick start** — [Download the project ZIP](https://github.com/Ward-Altal/Multi-Database-Project/archive/refs/heads/main.zip), choose **Extract All**, then double-click **Start Live.cmd**. The browser opens automatically when the databases are ready.

## Before you start

- Use an up-to-date Windows 10 or 11 PC with an x64 processor that supports AVX. Allow at least 8 GB of RAM and 4 GB of free disk space.
- Connect to the internet for the first run. The launcher downloads about **895 MB** of software. Allow several minutes, depending on your connection.
- Windows PowerShell and Windows curl handle setup. You can skip installing Git, Docker, Python, Java and the databases yourself.

## 1. Download and extract the project

1. Open the [GitHub repository](https://github.com/Ward-Altal/Multi-Database-Project) and select **Code → Download ZIP**. If the repository is private, sign in with a GitHub account that has access.
2. In Downloads, right-click `Multi-Database-Project-main.zip` and choose **Extract All**. Choose a short folder path where you can save files, such as `C:\Masar`.
3. Open the extracted folder, then open `Multi-Database-Project-main`. You should see **Start Live.cmd** and the **Masar** folder side by side. Keep them together.

If you already cloned the repository, open the clone and continue below.

## 2. Start the live demo

Double-click **Start Live.cmd**. If Windows hides file extensions, look for **Start Live** with the type **Windows Command Script**.

**Keep the command window open.** On the first run, the launcher downloads and verifies portable Python, Java, database drivers and all four database servers. It starts the servers, loads the sample data and opens the website. Wait for this message before using the site.

```text
Masar is ready at http://127.0.0.1:8787/
```

If the browser does not open, visit [http://127.0.0.1:8787/](http://127.0.0.1:8787/) on the same computer.

## 3. Check that all four databases are running

1. Select **Sign in → Use demo visitor · Sara**. No password is needed.
2. Open a heritage site such as **Hisham’s Palace**.
3. Look for **Behind the page / 4 live databases**. Expand it to see how the databases contributed to the page.

If you see **Rehearsal · simulated stores**, you opened the practice version. Use **Start Live.cmd** and open the website on port **8787** for the live presentation.

## 4. Stop and restart

- **To stop**, return to the command window, press **Enter** and wait for it to close. Closing the browser alone leaves the databases running.
- **To restart**, double-click **Start Live.cmd** in the same extracted folder. It reuses the downloaded software and your saved demo data.

Each computer has its own copy of the sample data. Bookings and reviews stay on that computer. Keep the `LocalRuntime` folder with the project to preserve them, and leave it out of GitHub.

## Troubleshooting

| What happened | What to do |
| --- | --- |
| GitHub shows 404 | Sign in to GitHub and check that the repository owner has granted you access. |
| The launcher is missing or asks you to extract the ZIP | Extract the entire ZIP. Run the file beside the `Masar` folder from the extracted copy. |
| A download stops | Check your connection, then run **Start Live.cmd** again. Setup reuses completed packages and tries to resume partial downloads. |
| A file repeatedly fails verification | Stop setup and share the exact error with the project maintainer so they can check the download. |
| A port is already in use | Stop any other running Masar demo with **Enter** and wait for shutdown before restarting. |
| Setup reports an access or path error | Extract a fresh copy to a short, writable folder. Keep your original copy if you have saved bookings. On a managed PC, ask the administrator about blocked programs. |
| A database fails to start | Read the last error in the command window and check the matching log in `LocalRuntime\state\`. See the [Windows troubleshooting guide](Masar/WINDOWS.md) for log names and ports. |

Use sample data only. The classroom databases run locally without authentication. Keep them off public networks and avoid real credentials.

## Optional launchers

| File | When to use it |
| --- | --- |
| **Rehearsal.cmd** | Practice with temporary data on port 8788. The first run downloads only portable Python. Changes disappear on exit. |
| **Start Cluster.cmd** | Demonstrate three local Cassandra nodes. Stop the regular live demo first and allow extra time and memory. |
| **Test Cluster.cmd** | Check the site before and after stopping one Cassandra node. Close the other launchers first. |

## Team presentation

The [20-slide presentation](Masar.pdf) gives each student five minutes. Laith opens with MongoDB, Maram covers Redis and Cassandra, Doha presents Neo4j, and Ward demonstrates the integrated app.

- [Printable guide](Presentation%20guide.pdf) includes one page per speaker and a shared Q&A page.
- [Interactive guide](Presentation%20guide.html) lets you jump to your section. After extracting the project ZIP, open **Presentation guide.html** in your browser.
- [Speaking notes on GitHub](Masar/DEMO.md) include the timed demo steps and presenter handoffs.

[Architecture, queries and tests](Masar/README.md)

## Other platforms or Docker

With Docker and Compose v2 running, open a terminal in the repository root.

```sh
cd Masar
docker compose up --build -d
docker compose logs -f app
```

Once the app is ready, open [Masar on port 8080](http://localhost:8080). Press Ctrl+C to leave the logs. Run `docker compose down` from the same directory to stop the services.

For an in-memory rehearsal with Python 3.11 or 3.12, run `python Masar/app.py --rehearse --open` from the repository root.
