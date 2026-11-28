# Stock Market ETL: reliable financial data ingestion

A Python portfolio project that fetches daily Yahoo Finance OHLCV data, validates it, and loads it into a dedicated PostgreSQL database. A SQLite/offline mode makes the core workflow reproducible without accounts, credentials, or network access.

## What this demonstrates
- Source normalization for flat and two-level yfinance columns.
- Explicit data-quality checks: missing/invalid prices, OHLC ranges, dates, integer volumes, and contradictory duplicate observations fail the run.
- Atomic upserts keyed by `(symbol, date)`, rather than a race-prone read-before-insert deduplication step.
- Transactional batches and corrected source-price updates.
- Configuration through `DATABASE_URL`; no embedded credentials and no credential-bearing exception logging.
- Repeatable tests and an honest distinction between demo results and production validation.

## Quick start (offline)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DATABASE_URL = 'sqlite:///demo.db'
python etl_pipeline_prof.py --ticker DEMO --start 2024-01-01 --end 2024-02-01 --csv synthetic_prices.csv --init-schema
python etl_pipeline_prof.py --ticker DEMO --start 2024-01-01 --end 2024-02-01 --csv synthetic_prices.csv
python -m unittest test_etl -v
```

The CSV is **synthetic test data**, not investment returns. Both runs process two observations and leave two rows, not four. The reported count is processed observations, not newly inserted records.

For live data, set `DATABASE_URL` privately to a dedicated demo PostgreSQL database, then omit `--csv`. Use ISO date arguments (`YYYY-MM-DD`); the end date is exclusive. Never put a real password in the command history, README, or Git. This program does not automatically read `.env` files.

## Schema and existing installations

`--init-schema` is for a **new demo database only**. The table uses a composite primary key on symbol/date. It does not migrate an existing `stock_data` table from the old version. Back up and review existing data, resolve duplicate keys, and perform a separately reviewed migration before using this loader against an older database. Do not point this portfolio demo at production.

## Validation and limitations

Unit tests cover parsing, rejection paths, repeated ingestion, multiple symbols and correction updates using SQLite. PostgreSQL SQL compilation is tested; a live PostgreSQL integration/concurrency test and live Yahoo availability are not claimed. The loader does not yet implement retries, scheduling, alerting or corporate-action-adjusted return calculations. Raw OHLC prices must not be used as total-return measures without adjustment. Market-data licensing and Yahoo Finance usage restrictions remain applicable.

### Executed validation November 27 2026

The previous statement describes the initial PR. The updated branch has **26
passing tests**: 23 validation/SQLite cases and 3 real PostgreSQL integration
cases. Local PostgreSQL 17 ran in a new loopback-only instance on port 55439;
each test created and removed its own unique schema. Verified repeated upserts,
corrected prices, multiple symbols and rollback of the entire load after an
injected failure in the second batch. No existing user database was modified.
Python 3.13.14 with pinned `requirements-test.txt` was used. CI provides its own
PostgreSQL 17 service and runs the same suite. Live Yahoo and concurrent writers
remain unvalidated; existing-schema migration is still a separate task.

Run `python -W error -m unittest test_etl test_postgres -v`. Set
`TEST_DATABASE_URL` to a dedicated PostgreSQL test instance to execute integration
tests; otherwise those three tests are explicitly skipped. The CI password is
a public, synthetic fixture for a disposable service, not a real credential.

### English project explanation

The pipeline separates normalization from transactional storage. OHLCV records
must have valid dates, finite positive prices, consistent high/low ranges and
nonnegative signed-64-bit volumes. Symbol normalization now rejects contradictory
records such as `AAPL` and `aapl` that collapse to the same key. String `NaT`,
nonstring symbols and duplicate column labels fail explicitly.

The `(symbol,date)` primary key supports idempotent upserts. Batches share one
transaction: a later failure rolls back earlier writes. The integration test
demonstrates this on the actual PostgreSQL engine, rather than merely compiling
SQL. This can support fintech analytics ingestion once operational monitoring,
provider validation, licensing and schema migration are completed.
Interview question: why is checking for existing dates before inserting unsafe?
Two writers can both observe an absent key; a unique constraint and atomic
upsert make the database enforce the invariant.

### Explicación del proyecto en español

El flujo separa la normalización del almacenamiento transaccional. Exige fechas
válidas, precios positivos y finitos, rangos OHLC coherentes y volúmenes enteros
no negativos de 64 bits. La normalización de símbolos rechaza registros
contradictorios como `AAPL` y `aapl` que terminan en la misma clave. También
rechaza `NaT` como texto, símbolos no textuales y columnas duplicadas.

La clave primaria `(símbolo,fecha)` permite actualizar o insertar sin duplicar.
Los lotes comparten una transacción: si falla un lote posterior, se revierten
los anteriores. La prueba lo demuestra en PostgreSQL real, no solo generando
SQL. Este componente puede alimentar aplicaciones fintech cuando se completen
monitoreo, validación del proveedor, licencias y migración del esquema.
Pregunta de entrevista: ¿por qué no basta con consultar fechas antes de insertar?
Dos procesos pueden observar la misma ausencia; una restricción única y un
upsert atómico hacen que la base de datos garantice la consistencia.

## Security note

An earlier source version included a database credential. Removing it from current code does **not** revoke it or erase Git history. The owner must rotate it anywhere it remains valid, check for reuse and review access. This update preserves repository history; no secret value is reproduced here.

## Next evidence-driven extension

Combine this validated ingestion with a data-quality report (missing sessions, stale observations and cross-provider checks), then feed a walk-forward risk dashboard. Keep data lineage and validation evidence with each output rather than adding unsupported performance claims.
