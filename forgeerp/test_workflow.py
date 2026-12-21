"""Run only against an isolated database named forge_test."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi.testclient import TestClient

import engine
from api import app


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with engine.connect() as db:
            if db.info.dbname != "forge_test" or "DATABASE_URL" not in os.environ:
                raise RuntimeError("Set DATABASE_URL to a disposable forge_test database.")
        engine.initialize()
        cls.client = TestClient(app)

    def setUp(self):
        with engine.connect() as db:
            db.execute("TRUNCATE operation, sale, stock, transfer, movement RESTART IDENTITY")
        engine.initialize()

    def post(self, action, order=None, token=None, **values):
        return self.client.post("/api/commands", json=dict(
            action=action, order=order, token=str(token or uuid4()), **values))

    def step(self, *args, **kw):
        result = self.post(*args, **kw)
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()

    def tearDown(self):
        state = engine.snapshot()
        self.assertEqual(state["errors"], [])
        self.assertEqual(state["value"], state["ledger"])

    def test_end_to_end(self):
        order = engine.snapshot()["orders"][-1]
        self.assertEqual(order["build"], 12)
        self.assertEqual({i["sku"]: i["buy"] for i in order["parts"] if i["buy"]},
                         {"LED": 20, "ARM": 10, "BSE": 4})
        self.step("receive", 1, quote=14440)
        for action in ("build", "reserve", "ship", "pay"):
            self.step(action, 1)
        data = engine.snapshot()
        self.assertEqual(data["orders"][-1]["status"], "paid")
        self.assertEqual(data["products"]["AR"]["qty"], 0)
        self.assertEqual(data["journal"][0]["amount"], 82600)
        self.assertEqual(self.post("pay", 1).status_code, 409)

    def test_rollback(self):
        for action in ("build", "ship", "reserve", "pay"):
            self.assertEqual(self.post(action, 1).status_code, 409)
        self.assertEqual(len(engine.snapshot()["history"]), 1)

    def test_compare_quote(self):
        self.assertEqual(self.post("receive", 1, quote=100).status_code, 409)
        self.assertEqual(len(engine.snapshot()["journal"]), 1)

    def test_cancel_releases(self):
        self.step("reserve", 4)
        self.step("cancel", 4)
        self.assertEqual(engine.snapshot()["products"]["AX"]["free"], 4)
        self.assertEqual(self.post("ship", 4).status_code, 409)

    def test_race(self):
        ids = [self.step("create", customer=f"Buyer {n}", sku="LX", units=1)["order"]
               for n in range(32)]
        with ThreadPoolExecutor(12) as workers:
            codes = list(workers.map(lambda oid: self.post("reserve", oid).status_code, ids))
        self.assertEqual(codes.count(200), 10)
        self.assertEqual(codes.count(409), 22)

    def test_replay(self):
        token = uuid4()
        with ThreadPoolExecutor(8) as workers:
            responses = list(workers.map(lambda _: self.step("receive", 1, token, quote=14440), range(20)))
        self.assertTrue(all(x == responses[0] for x in responses))
        self.assertEqual(len(engine.snapshot()["journal"]), 2)
        self.assertEqual(self.post("build", 1, token).status_code, 409)

    def test_inspect_drift(self):
        with engine.connect() as db:
            db.execute("UPDATE stock SET qty=qty+1 WHERE sku='LED'")
        data = engine.snapshot()
        with engine.connect() as db:
            db.execute("UPDATE stock SET qty=qty-1 WHERE sku='LED'")
        self.assertEqual(data["errors"], [{"sku": "LED"}])
        self.assertNotEqual(data["ledger"], data["value"])

    def test_validation(self):
        for qty in (0, -1, 10001):
            self.assertEqual(self.post("create", customer="Acme", sku="AR", units=qty).status_code, 422)
        self.assertEqual(self.post("create", customer="Acme", sku="ARM", units=2).status_code, 409)
        self.assertEqual(self.post("ship", 999).status_code, 409)

    def test_double_shipping(self):
        self.step("reserve", 2)
        with ThreadPoolExecutor(6) as workers:
            codes = list(workers.map(lambda _: self.post("ship", 2).status_code, range(10)))
        self.assertEqual(codes.count(200), 1)
        self.assertEqual(codes.count(409), 9)
        self.assertEqual(len(engine.snapshot()["journal"]), 3)
