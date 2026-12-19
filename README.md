# Masar · Palestine heritage tourism

The application and database setup live in [Masar](Masar/). See the [setup guide](Masar/README.md) for database models, tests and the optional three-node Cassandra cluster.

## Run the live demo

Start Docker with Compose v2, then run these commands from the cloned repository.

```sh
cd Masar
docker compose up --build -d
docker compose logs -f app
```

Once the app is ready, open [Masar on port 8080](http://localhost:8080). Choose **Sign in**, then **Use demo visitor · Sara**. Press Ctrl+C to leave the logs. Run `docker compose down` from the same directory to stop the services.

## Rehearse with Python

With Python 3.11 or 3.12, run `python Masar/app.py --rehearse --open` from the repository root. This uses in-memory sample data that resets on exit.

The Windows launchers in the root require a separate local `LocalRuntime` folder. Git excludes these binaries and local database files. The [presentation walkthrough](Masar/DEMO.md) covers the booking and analytics demonstration.
