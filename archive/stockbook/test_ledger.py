import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from contextlib import closing
from ledger import Ledger, Conflict
from api import create_app
from fastapi.testclient import TestClient


class StockTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Ledger(tmp.name + '/test.db')
        self.cmd = self.db.apply
        self.cmd('start', 'receive', items={'A': 10, 'B': 5})

    def test_conflict_rolls_back_every_line(self):
        with self.assertRaises(Conflict):
            self.cmd('k', 'reserve', 'o', {'A': 8, 'B': 6})
        self.assertEqual(self.db.inventory()[0]['held'], 0)
        self.cmd('k', 'reserve', 'o', {'A': 10, 'B': 5})
        self.assertEqual(self.db.audit(), [])

    def test_replay_after_shipping(self):
        original = self.cmd('k', 'reserve', 'o', {'A': 2, 'B': 1})
        self.cmd('ship', 'ship', 'o')
        self.assertEqual(original, self.cmd('k', 'reserve', 'o', {'B': 1, 'A': 2}))
        self.assertEqual(self.db.inventory()[0]['available'], 8)
        self.assertEqual(self.db.audit(), [])
        with self.assertRaises(Conflict):
            self.cmd('r', 'release', 'o')

    def test_release(self):
        self.cmd('k','reserve','o',{'B': 5})
        self.cmd('cancel','release','o')
        self.assertEqual(self.db.inventory()[1]['available'], 5)
        self.assertEqual(self.db.audit(), [])
        with self.assertRaises(Conflict):
            self.cmd('ship','ship','o')

    def test_invalid_inputs(self):
        for q in (True, -1, 0, 1.1, 1000001):
            with self.assertRaises(ValueError):
                self.cmd('k', 'reserve', 'o', {'B': q})
        with self.assertRaises(Conflict):
            self.cmd('start', 'receive', items={'A': 1})

    def test_drift(self):
        with closing(self.db.connect()) as db:
            db.execute("UPDATE balances SET stock=11 WHERE sku='A'")
        self.assertEqual(self.db.audit()[0]['logged'], 10)

    def test_race(self):
        start = Barrier(32)
        def attempt(i):
            start.wait(timeout=10)
            try:
                self.cmd(str(i), 'reserve', 'order-'+str(i), {'A': 1})
                return True
            except Conflict:
                return False
        with ThreadPoolExecutor(32) as pool:
            self.assertEqual(sum(pool.map(attempt, range(32))), 10)
        self.assertEqual(self.db.inventory()[0]['available'], 0)
        self.assertEqual(self.db.audit(), [])

    def test_retries(self):
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda _: self.cmd('dup','receive', items={'B': 1}), range(40)))
        self.assertEqual(self.db.inventory()[1]['stock'], 6)

    def test_http(self):
        with TestClient(create_app(self.db.path)) as c:
            headers = {'Idempotency-Key': 'x'}
            body = {'action':'reserve', 'order':'sale', 'items':{'B':5}}
            for _ in range(2):
                self.assertEqual(c.post('/commands',json=body,headers=headers).status_code,200)
            self.assertEqual(c.get('/inventory').json()[1]['available'],0)
            body['items']['B'] = 4
            self.assertEqual(c.post('/commands',json=body,headers=headers).status_code,409)
            self.assertEqual(c.post('/commands',json=body).status_code,422)
            self.assertEqual(c.get('/discrepancies').json(),[])
