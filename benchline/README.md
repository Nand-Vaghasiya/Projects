# Benchline | Repair operations for Odoo 19

A repair workshop needs to assign the next job, check warranty coverage and catch a repeat failure before handing a device back. Benchline extends Odoo's existing repair orders and tracked serial numbers. The native repair workflow still handles parts and completion.

![Odoo service desk with intake, confirmed and in-progress repairs](desk.webp)

## Reproduce in a disposable database

Use a working Odoo 19 Community source checkout with its Python dependencies installed and PostgreSQL accessible to a non-root user. Start in this folder with the Odoo Python environment activated. Choose a new database name and a free HTTP port. Set the path in the first line.

```sh
ODOO=/absolute/path/to/odoo
ADDONS="$ODOO/addons,$(dirname "$PWD")"
createdb bench_fresh
python "$ODOO/odoo-bin" -d bench_fresh --addons-path="$ADDONS" -i benchline \
  --with-demo --test-tags /benchline --stop-after-init --http-interface=127.0.0.1 -p 8098
python "$ODOO/odoo-bin" shell -d bench_fresh --addons-path="$ADDONS" --no-http < sample.py
python "$ODOO/odoo-bin" -d bench_fresh --addons-path="$ADDONS" --http-interface=127.0.0.1 -p 8098
```

Use the local demo administrator at [localhost:8098](http://localhost:8098). The optional [sample script](sample.py) commits nine synthetic orders and staggers their deadlines. Run it once in a fresh database. Keep the demo private.

## Walk through a job

1. Under **Repairs → Service desk**, filter overdue tickets or search for Orion. Open the ticket to inspect its repair form.
2. As an Inventory manager, add a technician with Inventory access and the matching qualification under **Technician skills**. Set an hour-aligned UTC slot, such as 10:30 IST, and choose **Assign least busy specialist**. Try the same hour on another order.
3. On a serial-tracked item, record the warranty end date. **Apply serial warranty** checks coverage on the intake date, including the last covered day.
4. Complete diagnosis, the customer summary and the functional check. A matching fault on the same serial in the same company within 90 days of a previous completion also needs an extended load test.
5. A signed-in customer can visit `/my/repairs` for their latest 50 categorized orders. Only their own contact matches. Internal notes stay private and the summary appears after completion.

## Design and limits

- [Dispatch and checks](service.py) apply to categorized jobs. A partial unique index on technician and start time protects active bookings across companies. Concurrent conflicts may require retrying another slot. This model handles fixed one-hour bookings.
- The [Owl board](static/src) displays the first 100 open jobs by deadline. A scheduled action checks up to 200 overdue assigned jobs every 15 minutes. The targets are four elapsed hours for urgent jobs and 48 otherwise. Each ticket gets one escalation.
- [16 Odoo tests](tests/test_service.py) include a native repair cycle, a database booking collision, repeat faults, escalation, QWeb HTML rendering and authenticated portal requests. PDF output requires a separately configured Odoo PDF renderer and was not tested.
