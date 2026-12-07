import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError

from server import create_server, summarize, validate


class Expenses(unittest.TestCase):
    expense = dict(title="Такси", payer="Аня", people=["Аня", "Борис", "Вера"], kopecks=100)

    def test_rounding(self):
        state = summarize([self.expense])
        self.assertEqual(state["balances"], {"Аня": 66, "Борис": -33, "Вера": -33})
        self.assertEqual(sum(t["kopecks"] for t in state["transfers"]), 66)

    def test_offset(self):
        other = dict(self.expense, payer="Борис", kopecks=99)
        self.assertEqual(summarize([self.expense, other])["transfers"], [
            {"from": "Вера", "to": "Аня", "kopecks": 33},
            {"from": "Вера", "to": "Борис", "kopecks": 33}])

    def test_invalid(self):
        for change in [dict(people=[]), dict(payer="Нет"), dict(kopecks=True),
                       dict(kopecks=-1), dict(people=["Аня", "Аня"])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(dict(self.expense, **change))

    def test_api_and_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "test.db")
            for first in [True, False]:
                with create_server(("127.0.0.1", 0), path) as api:
                    thread = threading.Thread(target=api.serve_forever)
                    thread.start()
                    url = f"http://127.0.0.1:{api.server_port}/expenses"
                    try:
                        if first:
                            with self.assertRaises(HTTPError) as err:
                                urlopen(Request(url, data=b'{}'))
                            self.assertEqual(err.exception.code, 400)
                            with urlopen(Request(url, data=json.dumps(self.expense).encode())) as res:
                                self.assertEqual(res.status, 201)
                        with urlopen(url) as res:
                            self.assertEqual(json.load(res), summarize([self.expense]))
                    finally:
                        api.shutdown()
                        thread.join()
