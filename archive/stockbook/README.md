# Stockbook

Local reservation service for whole-unit inventory. One SQLite transaction handles the order, all SKU balances, an idempotency record and the movement journal. A retry returns the original response even after shipment. Changing the body while reusing the same key returns HTTP 409.

## Run in this directory

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python -m uvicorn api:create_app --factory --host 127.0.0.1
```

Open http://127.0.0.1:8000/docs and try POST /commands. Supply a different Idempotency-Key header per row. Repeat the second row with the same key to simulate a lost response.

| Key | JSON body |
| --- | --- |
| r1 | `{"action":"receive","items":{"Bolt":10}}` |
| r2 | `{"action":"reserve","order":"SO7","items":{"Bolt":8}}` |
| r3 | `{"action":"reserve","order":"SO8","items":{"Bolt":4}}` |
| r4 | `{"action":"ship","order":"SO7"}` |

The third request conflicts. GET /inventory should finish with two pieces available. GET /discrepancies should return an empty array. Replace ship with release on a fresh reserved order to return the held units to availability.

## Why it works

BEGIN IMMEDIATE serializes writers before checking the request key. A conditional update and a database check enforce 0 ≤ held ≤ stock. A failed line rolls back all earlier updates in that transaction. The audit query reconciles quantities with journal sums and open order lines. The journal is maintained by the application, not tamper-proof.

This demonstration has no authentication or production hosting. SQLite has one writer at a time. For a multi-warehouse PostgreSQL port, lock the relevant rows in the same sorted SKU order, enforce request uniqueness and retry a failed transaction as a whole. Measure contention before choosing a lock strategy.
