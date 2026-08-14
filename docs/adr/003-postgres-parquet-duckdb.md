# PostgreSQL + Parquet/DuckDB

## Status

Accepted

## Decision

Postgres is operational truth; Parquet/DuckDB handles analytical history. Local/dev may use SQLite with the same SQLAlchemy models.

## Reason

Avoid forcing one storage engine to handle both transactional application state and large historical scans.
