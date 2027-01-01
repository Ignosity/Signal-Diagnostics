"""Local snapshots for reports and incident timelines."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from python_core.policy import now


class History:
    """Store user-named diagnostic snapshots in SQLite."""
    def __init__(self, directory):
        """Create the named-run table under the supplied local data directory."""
        self.path = Path(directory) / "run-history.sqlite"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, saved TEXT, name TEXT, report TEXT)")

    def save(self, data):
        """Validate a run name and report, store the JSON snapshot, and return its row ID.

        Refuses oversized reports before writing to SQLite.
        """
        name, report = data.get("name"), data.get("report")
        if not isinstance(name, str) or not name.strip() or len(name) > 80 or not isinstance(report, dict):
            raise ValueError("Use a baseline name of 1–80 characters and include a report.")
        encoded = json.dumps(report, allow_nan=False)
        if len(encoded.encode()) > 262144:
            raise ValueError("The report exceeds the local history size limit.")
        with closing(sqlite3.connect(self.path)) as db, db:
            cursor = db.execute("INSERT INTO runs(saved,name,report) VALUES(?,?,?)",(now(),name.strip(),encoded))
            return cursor.lastrowid

    def list(self):
        """List saved run IDs, names and timestamps newest first without opening their report bodies."""
        with closing(sqlite3.connect(self.path)) as db:
            return [{"id":i,"saved":t,"name":n} for i,t,n in db.execute("SELECT id,saved,name FROM runs ORDER BY id DESC")]

    def get(self, ident):
        """Load a saved report by integer ID or raise ValueError if it is unavailable."""
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT saved,name,report FROM runs WHERE id=?",(ident,)).fetchone()
        if row is None:
            raise ValueError("Saved run is unavailable.")
        return {"id":ident,"saved":row[0],"name":row[1],"report":json.loads(row[2])}
