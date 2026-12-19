"""Connection settings. Override with environment variables if needed."""

import os

CASSANDRA_HOSTS = os.getenv("CASSANDRA_HOSTS", "127.0.0.1").split(",")
CASSANDRA_PORT = int(os.getenv("CASSANDRA_PORT", "9042"))


# Replication factor: 1 for the single-node compose file, 3 for the 3-node cluster.
CASSANDRA_RF = int(os.getenv("CASSANDRA_RF", "1"))

# Consistency level: ONE is fine with RF=1; with RF=3 we use QUORUM (R + W > N).
CASSANDRA_CL = os.getenv("CASSANDRA_CL", "ONE" if CASSANDRA_RF == 1 else "QUORUM")

REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
