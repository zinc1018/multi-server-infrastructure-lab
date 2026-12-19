"""Destructive test scenarios are confined to the ephemeral CI project."""
import json
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from pydantic import ValidationError
from ingest import ingest
from storage import connect

sample = json.loads(Path("sample.json").read_text())
with ThreadPoolExecutor(2) as pool:
    assert list(pool.map(ingest, ["sample.json"] * 2)) == [{"REPLAY": 6}] * 2
with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "batch.json"
    new = dict(sample[0], number="INV-2001")
    file.write_text(json.dumps([new, dict(sample[1], qty=-1)]))
    try:
        ingest(file)
    except ValidationError:
        pass
    else:
        raise AssertionError("invalid batch accepted")
    file.write_text(json.dumps([new, dict(sample[0], gross=1)]))
    assert ingest(file) == {"REVIEW": 1, "CONFLICT": 1}
with connect() as db:
    assert db.execute("SELECT COUNT(*) AS n FROM invoices").fetchone()["n"] == 7
    assert db.execute("SELECT COUNT(*) AS n FROM events").fetchone()["n"] == 20
    assert db.execute("SELECT reasons FROM invoices WHERE number='INV-2001'").fetchone()["reasons"] == ["PO_ALREADY_MATCHED"]
    assert db.execute("SELECT payload FROM invoices WHERE number='INV-1041'").fetchone()["payload"] == sample[0]
print("PASS concurrent replay, invalid batch, reused PO, conflicting key, audit counts")
