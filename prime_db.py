"""One connection per operation, created and closed on the calling thread."""
from contextlib import closing, contextmanager
import sqlite3


def connect(path, **options):
    db = sqlite3.connect(path, timeout=5, **options)
    try:
        db.execute("PRAGMA busy_timeout=5000")
        if db.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
            db.execute("PRAGMA journal_mode=WAL").fetchone()
        return db
    except BaseException:
        db.close()
        raise


@contextmanager
def transaction(path):
    with closing(connect(path)) as db, db:
        yield db
