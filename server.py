import json
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def validate(data):
    if not isinstance(data, dict):
        raise ValueError("Ожидается объект расхода")
    title = data.get("title")
    payer = data.get("payer")
    amount = data.get("kopecks")
    people = data.get("people")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120:
        raise ValueError("Введите название до 120 символов")
    if not isinstance(people, list) or not 1 <= len(people) <= 100:
        raise ValueError("Укажите от 1 до 100 участников")
    if any(not isinstance(p, str) or not 1 <= len(p.strip()) <= 60 for p in people):
        raise ValueError("Введите имена до 60 символов")
    people = [p.strip() for p in people]
    if len(set(people)) != len(people) or payer not in people:
        raise ValueError("Имена должны различаться, а плательщик должен быть среди участников")
    if type(amount) is not int or not 1 <= amount <= 100_000_000_00:
        raise ValueError("Сумма должна быть от 1 копейки до 100 млн рублей")
    return dict(title=title.strip(), payer=payer, kopecks=amount, people=people)


def summarize(expenses):
    balances = {}
    for e in expenses:
        share, extra = divmod(e["kopecks"], len(e["people"]))
        for i, p in enumerate(e["people"]):
            balances[p] = balances.get(p, 0) - share - int(i < extra)
        balances[e["payer"]] += e["kopecks"]
    debts = [[p, -v] for p, v in sorted(balances.items()) if v < 0]
    credits = [[p, v] for p, v in sorted(balances.items()) if v > 0]
    transfers = []
    j = 0
    for debtor, debt in debts:
        while debt:
            value = min(debt, credits[j][1])
            transfers.append({"from": debtor, "to": credits[j][0], "kopecks": value})
            debt -= value
            credits[j][1] -= value
            if credits[j][1] == 0:
                j += 1
    return dict(expenses=expenses, balances=balances, transfers=transfers)


class API(BaseHTTPRequestHandler):
    def reply(self, status, data=None):
        body = json.dumps(data, ensure_ascii=False).encode() if data is not None else b""
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.reply(204)

    def do_GET(self):
        if self.path != "/expenses":
            return self.reply(404)
        with closing(sqlite3.connect(self.server.db_path)) as db:
            rows = db.execute("SELECT payload FROM expenses ORDER BY id")
            self.reply(200, summarize([json.loads(r[0]) for r in rows]))

    def do_POST(self):
        if self.path != "/expenses":
            return self.reply(404)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 65536:
                raise ValueError("Недопустимый размер запроса")
            expense = validate(json.loads(self.rfile.read(size)))
        except (ValueError, RecursionError) as err:
            return self.reply(400, {"error": str(err)})
        with closing(sqlite3.connect(self.server.db_path)) as db, db:
            db.execute("INSERT INTO expenses(payload) VALUES (?)", (json.dumps(expense),))
        self.reply(201, expense)


def create_server(address, path):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
    server = ThreadingHTTPServer(address, API)
    server.db_path = path
    return server


if __name__ == "__main__":
    create_server(("0.0.0.0", 8000), os.getenv("EXPENSE_DB", "expenses.db")).serve_forever()
