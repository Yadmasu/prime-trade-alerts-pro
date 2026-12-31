"""One connection per operation, created and closed on the calling thread."""
from contextlib import closing, contextmanager
import sqlite3
import time
from threading import Lock

_wal_setup = Lock()


def connect(path, **options):
    db = sqlite3.connect(path, timeout=5, **options)
    try:
        db.execute("PRAGMA busy_timeout=5000")
        if db.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
            # Concurrent first opens can race at the read-to-write lock upgrade.
            with _wal_setup:
                until = time.monotonic() + 5
                while True:
                    try:
                        db.execute("PRAGMA journal_mode=WAL").fetchone()
                        break
                    except sqlite3.OperationalError as exc:
                        if getattr(exc, "sqlite_errorcode", None) != sqlite3.SQLITE_BUSY or time.monotonic() >= until:
                            raise
                        time.sleep(0.025)
        return db
    except BaseException:
        db.close()
        raise


@contextmanager
def transaction(path):
    with closing(connect(path)) as db, db:
        yield db
