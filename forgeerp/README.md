# ForgeERP | Assembly and order fulfilment

An order desk for a small lighting workshop. One PostgreSQL transaction records each stock change and the corresponding accounting entries. The operator can see why an order is blocked, purchase components, assemble lamps, reserve units, ship, collect payment and reconcile the books.

![An order for fourteen floor lamps with component demand and supplier pack quantities](screen.webp)

## Run locally

Use Python 3.12 and PostgreSQL with permission to create disposable databases. The commands assume local PostgreSQL user authentication. Run them from this folder.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
createdb forge
createdb forge_test
DATABASE_URL=dbname=forge_test python -m unittest -v
DATABASE_URL=dbname=forge uvicorn api:app --host 127.0.0.1 --port 8010
```

Open [the order desk](http://127.0.0.1:8010) or [API documentation](http://127.0.0.1:8010/docs). The first launch creates the schema and sample data. The tests truncate the transaction tables in **forge_test** between cases. Use a new, disposable database for the suite.

## Follow SO-0001

Studio Morvi orders 14 Arc lamps. Two are available. The remaining 12 require 24 LED modules. Stock covers 12 of those, and the supplier sells packs of 10. Buy 20 modules, which leaves eight after assembly. The same calculation applies to the arms and bases.

| Step | Expected result in a fresh database |
| --- | --- |
| Receive parts | ₹14,440 posted to inventory and payables |
| Assemble | 12 lamps added, parts consumed, total inventory value unchanged |
| Reserve | 14 lamps held against the order |
| Ship and invoice | ₹82,600 receivable and ₹37,520 cost of sales |
| Record payment | Invoice settled, inventory and ledger both at ₹20,980 |

Create another order to see how material requirements change. Only a reservation commits finished stock. Open orders can compete for parts. Cancel a reserved order to release the units. Inspect movements under **Inventory** and export entries under **Journal**.

## Failure cases

- [engine.py](engine.py) locks the order, then its finished product and components in SKU order. It recalculates availability under the locks. A changed purchase total or invalid transition returns HTTP 409. Stock and journal changes commit together.
- A command carries a unique UUID. Retrying the same payload returns the committed operation ID. A different payload with that UUID is rejected.
- [schema.sql](schema.sql) constrains held stock to the range from zero to on-hand units. A repeatable-read snapshot checks movement totals, open reservations and inventory at standard cost against journal entries.
- [Nine integration tests](test_workflow.py) include 32 competing orders for 10 units, 20 concurrent submissions of one receipt, competing shipments, rollback, cancellation and deliberate balance drift.

This is a local, single-workshop simulation with synthetic data, a one-level bill of materials and whole-rupee standard costs. It assumes immediate receipt, full shipment and full payment. It excludes tax, authentication and bank integrations. Keep it bound to localhost.
