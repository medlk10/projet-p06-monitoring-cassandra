"""Cree le keyspace et les tables a partir de database/schema.cql."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cassandra.cluster import Cluster

from app.config import CASSANDRA_HOST, CASSANDRA_PORT


def main():
    schema = (
        Path(__file__).resolve().parents[1] / "database" / "schema.cql"
    ).read_text(encoding="utf-8")

    statements = []
    for part in schema.split(";"):
        lines = [
            line for line in part.splitlines()
            if not line.strip().startswith("--")
        ]
        statement = "\n".join(lines).strip()
        if statement:
            statements.append(statement)

    cluster = Cluster([CASSANDRA_HOST], port=CASSANDRA_PORT, connect_timeout=10)
    try:
        session = cluster.connect()
        for statement in statements:
            session.execute(statement)
            print(statement.splitlines()[0])
    finally:
        cluster.shutdown()

    print("Base initialisee : monitoring_ks")


if __name__ == "__main__":
    main()
