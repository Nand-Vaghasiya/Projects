"""A file-backed inventory ledger for a single warehouse. All quantities are pieces."""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path


class Conflict(Exception):
    """The request is valid but conflicts with current state."""


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', value):
        raise ValueError('Expected a short alphanumeric ID or SKU')
    return value


class Ledger:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db:
            db.executescript(Path(__file__).with_name('schema.sql').read_text())

    def connect(self):
        conn = sqlite3.connect(self.path, isolation_level=None, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON')
        return conn

    def apply(self, key, action, order=None, items=None):
        """One committed result per request ID, even after later order changes."""
        identifier(key)
        if action not in ('receive', 'reserve', 'release', 'ship'):
            raise ValueError('Unknown action')
        if action != 'receive':
            identifier(order)
        elif order is not None:
            raise ValueError('Receipts do not use an order')
        if action in ('reserve', 'receive'):
            if not isinstance(items, dict) or not 1 <= len(items) <= 100:
                raise ValueError('Provide 1–100 SKU quantities')
            for sku, qty in items.items():
                identifier(sku)
                if type(qty) is not int or not 1 <= qty <= 1_000_000:
                    raise ValueError('Invalid quantity')
        elif items is not None:
            raise ValueError('Finalization uses the saved order lines')

        payload = json.dumps([action, order, items], sort_keys=True)
        with closing(self.connect()) as db, db:
            # Acquire the writer lock BEFORE checking the idempotency key or balances.
            db.execute('BEGIN IMMEDIATE')
            event = db.execute('SELECT * FROM events WHERE token=?', (key,)).fetchone()
            if event:
                if event['payload'] != payload:
                    raise Conflict('Request ID already used for a different operation')
                return json.loads(event['result'])
            if action == 'reserve':
                if db.execute('SELECT 1 FROM orders WHERE ref=?', (order,)).fetchone():
                    raise Conflict('Order already exists')
                db.execute("INSERT INTO orders VALUES (?, 'reserved')", (order,))
            elif action in ('ship', 'release'):
                target = 'shipped' if action == 'ship' else 'released'
                changed = db.execute("""UPDATE orders SET state=?
                    WHERE ref=? AND state='reserved'""", (target, order))
                if not changed.rowcount:
                    raise Conflict('Only reserved orders can ship or release')
                items = dict(db.execute('SELECT sku,qty FROM lines WHERE ref=?', (order,)))

            deltas = []
            for sku, qty in sorted(items.items()):
                on_hand = {'receive': qty, 'ship': -qty}.get(action, 0)
                held = {'reserve': qty, 'release': -qty, 'ship': -qty}.get(action, 0)
                if action == 'receive':
                    db.execute('INSERT OR IGNORE INTO balances VALUES (?,0,0)', (sku,))
                changed = db.execute("""UPDATE balances SET stock=stock+?, held=held+?
                    WHERE sku=? AND stock+? >= held+? AND held+? >= 0""",
                    (on_hand, held, sku, on_hand, held, held))
                if not changed.rowcount:
                    raise Conflict('Insufficient stock for ' + sku)
                if action == 'reserve':
                    db.execute('INSERT INTO lines VALUES (?,?,?)', (order, sku, qty))
                deltas.append((key, sku, on_hand, held))

            result = dict(request=key, action=action, order=order, items=items)
            db.execute('INSERT INTO events(token,payload,result) VALUES (?,?,?)',
                       (key, payload, json.dumps(result)))
            db.executemany('INSERT INTO movements VALUES (?,?,?,?)', deltas)
            return result

    def inventory(self):
        with closing(self.connect()) as db:
            return [dict(row) for row in db.execute(
                'SELECT *,stock-held AS available FROM balances ORDER BY sku')]

    def audit(self):
        """Reconcile materialized balances against both journal and open orders."""
        with closing(self.connect()) as db:
            return [dict(r) for r in db.execute("""
                WITH journal AS (
                    SELECT sku,SUM(physical) AS stock,SUM(reserved) AS held
                    FROM movements GROUP BY sku
                ), pending AS (
                    SELECT sku,SUM(qty) AS qty FROM lines JOIN orders USING(ref)
                    WHERE state='reserved' GROUP BY sku
                )
                SELECT b.sku,b.stock,b.held,j.stock AS logged,j.held AS logged_held,
                       COALESCE(p.qty,0) AS open_qty
                FROM balances b LEFT JOIN journal j USING(sku) LEFT JOIN pending p USING(sku)
                WHERE b.stock IS NOT j.stock OR b.held IS NOT j.held
                   OR b.held != COALESCE(p.qty,0) ORDER BY b.sku""")]
