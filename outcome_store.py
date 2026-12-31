"""Private replay results, separate from provider acceptance and actual fills."""
import prime_db
import sqlite3
import json
from outcome_replay import replay

def record_replay(path, event_key, bars, as_of_ms):
    with prime_db.transaction(path) as db:
        row = db.execute("SELECT accepted_at, signal FROM accepted WHERE event_key=?", (event_key,)).fetchone()
        if row is None:
            raise KeyError("unknown accepted event")
        accepted_at, raw = row
        # Exclude the partial minute of provider acceptance.
        start = (accepted_at * 1000 // 60000 + 1) * 60000
        result = replay(json.loads(raw), bars, start, as_of_ms)
        db.execute("CREATE TABLE IF NOT EXISTS replay_outcomes (event_key TEXT PRIMARY KEY, as_of_ms INTEGER NOT NULL, result TEXT NOT NULL)")
        db.execute("INSERT INTO replay_outcomes VALUES (?,?,?) ON CONFLICT(event_key) DO UPDATE SET as_of_ms=excluded.as_of_ms,result=excluded.result WHERE excluded.as_of_ms>=replay_outcomes.as_of_ms", (event_key, as_of_ms, json.dumps(result, allow_nan=False)))
        return result

def read_replay(path, event_key):
    with prime_db.transaction(path) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='replay_outcomes'").fetchone():
            return None
        row = db.execute("SELECT as_of_ms,result FROM replay_outcomes WHERE event_key=?", (event_key,)).fetchone()
        return dict(as_of_ms=row[0], outcome=json.loads(row[1]), basis="provider_acceptance_replay_not_actual_fill") if row else None
