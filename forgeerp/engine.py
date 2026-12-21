"""PostgreSQL is the transaction boundary for every command."""
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


class Conflict(Exception):
    pass


def connect():
    return psycopg.connect(os.getenv("DATABASE_URL", "dbname=forge"), row_factory=dict_row)


def initialize():
    with connect() as db:
        db.execute(Path(__file__).with_name("schema.sql").read_text())
        if not db.execute("SELECT 1 FROM operation LIMIT 1").fetchone():
            op = db.execute("""INSERT INTO operation(token,payload)
                VALUES(gen_random_uuid(),'{"action":"opening"}') RETURNING id""").fetchone()["id"]
            for sku, qty in dict(AX=4, AR=2, LX=10, KIT=24, ARM=16, LED=12, BSE=8, DRV=18).items():
                move(db, op, sku, qty)
            book(db, op, "Inventory", "Opening equity", valuation(db))
            db.execute("""INSERT INTO sale(customer,sku,units) VALUES
                ('Studio Morvi','AR',14), ('Kite Design','LX',8),
                ('Loom House','AX',12), ('Form Office','AX',4)""")


def move(db, op, sku, change=0, hold=0):
    row = db.execute("""UPDATE stock SET qty=qty+%s, held=held+%s WHERE sku=%s
        AND qty+%s>=held+%s AND held+%s>=0 RETURNING sku""",
        (change, hold, sku, change, hold, hold)).fetchone()
    if not row:
        raise Conflict(f"Insufficient free stock for {sku}. Refresh the plan.")
    db.execute("INSERT INTO movement VALUES (%s,%s,%s,%s)", (op, sku, change, hold))


def book(db, op, debit, credit, amount):
    db.execute("INSERT INTO transfer VALUES (%s,%s,%s,%s)", (op, debit, credit, amount))


def catalogue(db):
    return {r["sku"]: r for r in db.execute("""
        SELECT p.*, s.qty, s.held, s.qty-s.held AS free,
          COALESCE((SELECT sum(b.units*c.price) FROM bom b
                    JOIN product c ON c.sku=b.part WHERE b.parent=p.sku),p.price) AS cost
        FROM product p JOIN stock s USING(sku) ORDER BY p.sku""")}


def valuation(db):
    return sum(p["qty"] * p["cost"] for p in catalogue(db).values())


def plan(order, products, bom):
    item = products[order["sku"]]
    need = max(0, order["units"] - item["free"]) if order["status"] == "open" else 0
    lines = []
    for row in bom:
        if row["parent"] != order["sku"]:
            continue
        p = products[row["part"]]
        demand = row["units"] * need
        shortage = max(0, demand - p["free"])
        buy = (shortage + p["pack"] - 1) // p["pack"] * p["pack"]
        lines.append(dict(sku=p["sku"], demand=demand, buy=buy, value=buy*p["price"]))
    return dict(build=need, parts=lines, spend=sum(x["value"] for x in lines))


def command(token, data):
    with connect() as db:
        # The unique key also blocks concurrent replays until the first writer commits.
        row = db.execute("""INSERT INTO operation(token,payload) VALUES (%s,%s)
            ON CONFLICT DO NOTHING RETURNING id""", (token, Jsonb(data))).fetchone()
        if row is None:
            old = db.execute("SELECT * FROM operation WHERE token=%s", (token,)).fetchone()
            if old["payload"] != data:
                raise Conflict("This request key belongs to a different operation.")
            return {"order": old["sale_id"], "operation": old["id"]}
        op = row["id"]
        action = data["action"]
        if action == "create":
            created = db.execute("""INSERT INTO sale(customer,sku,units)
                SELECT %s, sku, %s FROM product WHERE sku=%s AND finished RETURNING id""",
                (data["customer"], data["units"], data["sku"])).fetchone()
            if not created:
                raise Conflict("Select a finished product.")
            oid = created["id"]
        else:
            oid = data["order"]
            sale = db.execute("SELECT * FROM sale WHERE id=%s FOR UPDATE", (oid,)).fetchone()
            if not sale:
                raise Conflict("Unknown order.")
            fulfill(db, sale, op, action, data.get("quote"))
        db.execute("UPDATE operation SET sale_id=%s WHERE id=%s", (oid, op))
        return {"order": oid, "operation": op}


def fulfill(db, sale, op, action, quote):
    sku, qty, state = sale["sku"], sale["units"], sale["status"]
    # Every writer acquires shared component rows in the same order.
    db.execute("""SELECT sku FROM stock WHERE sku=%s OR sku IN
        (SELECT part FROM bom WHERE parent=%s) ORDER BY sku FOR UPDATE""", (sku, sku)).fetchall()
    products = catalogue(db)
    p = products[sku]
    details = plan(sale, products, db.execute("SELECT * FROM bom ORDER BY part"))
    if state == "open" and action == "receive" and details["spend"]:
        if quote != details["spend"]:
            raise Conflict("Purchase total changed. Review the latest quote.")
        for line in details["parts"]:
            if line["buy"]:
                move(db, op, line["sku"], line["buy"])
        book(db, op, "Inventory", "Payables", details["spend"])
    elif state == "open" and action == "build" and details["build"] and not details["spend"]:
        for line in details["parts"]:
            move(db, op, line["sku"], -line["demand"])
        move(db, op, sku, details["build"])
    elif state == "open" and action == "reserve":
        move(db, op, sku, hold=qty)
        state = "reserved"
    elif state in ("open", "reserved") and action == "cancel":
        if state == "reserved":
            move(db, op, sku, hold=-qty)
        state = "cancelled"
    elif state == "reserved" and action == "ship":
        move(db, op, sku, -qty, -qty)
        book(db, op, "Receivables", "Sales", qty*p["price"])
        book(db, op, "Cost of sales", "Inventory", qty*p["cost"])
        state = "shipped"
    elif state == "shipped" and action == "pay":
        book(db, op, "Bank", "Receivables", qty*p["price"])
        state = "paid"
    else:
        raise Conflict("That step is unavailable. Check order status and material requirements.")
    db.execute("UPDATE sale SET status=%s WHERE id=%s", (state, sale["id"]))


def snapshot():
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        products = catalogue(db)
        orders = db.execute("SELECT * FROM sale ORDER BY id DESC").fetchall()
        bom = db.execute("SELECT * FROM bom ORDER BY part").fetchall()
        for order in orders:
            order.update(plan(order, products, bom))
        journal = db.execute("SELECT * FROM transfer ORDER BY op DESC").fetchall()
        value = valuation(db)
        ledger = sum(r["amount"] * ((r["debit"] == "Inventory") - (r["credit"] == "Inventory"))
                     for r in journal)
        errors = db.execute("""SELECT s.sku FROM stock s
          LEFT JOIN (SELECT sku,sum(delta) qty,sum(reserved) held FROM movement GROUP BY sku) m USING(sku)
          LEFT JOIN (SELECT sku,sum(units) held FROM sale WHERE status='reserved' GROUP BY sku) o USING(sku)
          WHERE s.qty<>coalesce(m.qty,0) OR s.held<>coalesce(m.held,0) OR s.held<>coalesce(o.held,0)""").fetchall()
        history = db.execute("""SELECT id, created, sale_id, payload->>'action' AS action
                                FROM operation ORDER BY id DESC""").fetchall()
        movements = db.execute("SELECT * FROM movement ORDER BY op DESC,sku").fetchall()
        return dict(products=products, orders=orders, journal=journal, value=value,
                    ledger=ledger, errors=errors, history=history, movements=movements)
