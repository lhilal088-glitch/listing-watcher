"""Remembers every listing the watcher has seen, so each day's report can say what is NEW and what changed price."""
import sqlite3, json, datetime as dt

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS listings(
            key TEXT PRIMARY KEY, kind TEXT, society TEXT, first_seen TEXT, last_seen TEXT,
            price REAL, prev_price REAL, price_changed_on TEXT, data TEXT)""")
        self.db.commit()

    def upsert(self, key, kind, society, price, data, today=None):
        today = today or dt.date.today().isoformat()
        row = self.db.execute("SELECT first_seen, price, prev_price, price_changed_on FROM listings WHERE key=?", (key,)).fetchone()
        if row is None:
            self.db.execute("INSERT INTO listings VALUES(?,?,?,?,?,?,?,?,?)",
                            (key, kind, society, today, today, price, None, None, json.dumps(data)))
            self.db.commit()
            return {'is_new': True, 'first_seen': today, 'days_listed': 0, 'price_change': 0, 'prev_price': None}
        first_seen, old_price, prev_price, changed_on = row
        if price and old_price and abs(price - old_price) > 0.5:
            prev_price, changed_on = old_price, today
        self.db.execute("UPDATE listings SET last_seen=?, price=?, prev_price=?, price_changed_on=?, data=? WHERE key=?",
                        (today, price, prev_price, changed_on, json.dumps(data), key))
        self.db.commit()
        d0 = dt.date.fromisoformat(today)
        recent = bool(changed_on) and (d0 - dt.date.fromisoformat(changed_on)).days <= 3
        change = (1 if price > prev_price else -1) if (recent and prev_price and price and price != prev_price) else 0
        return {'is_new': first_seen == today, 'first_seen': first_seen, 'days_listed': (d0 - dt.date.fromisoformat(first_seen)).days,
                'price_change': change, 'prev_price': prev_price if recent else None}
