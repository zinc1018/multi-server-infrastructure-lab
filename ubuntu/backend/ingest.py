"""Validate the entire input before starting an atomic batch."""
import argparse
from collections import Counter
import json
from pathlib import Path

from psycopg.types.json import Jsonb
from matching import Invoice, reconcile
from storage import connect


def record(db, invoice):
    key = (invoice.supplier, invoice.number)
    data = invoice.model_dump()
    prior = db.execute("SELECT payload FROM invoices WHERE supplier=%s AND number=%s",
                       key).fetchone()
    if prior:
        outcome = "REPLAY" if data == prior["payload"] else "CONFLICT"
    else:
        order = db.execute("SELECT * FROM purchase_orders WHERE po=%s",
                           (invoice.po,)).fetchone()
        reasons = reconcile(invoice, order)
        if not reasons and db.execute(
            "SELECT 1 FROM invoices WHERE po=%s AND cardinality(reasons)=0",
            (invoice.po,)
        ).fetchone():
            reasons.append("PO_ALREADY_MATCHED")
        db.execute("""INSERT INTO invoices
                    (supplier,number,po,payload,reference_data,reasons)
                    VALUES (%s,%s,%s,%s,%s,%s)""",
                   (*key, invoice.po, Jsonb(data), Jsonb(order) if order else None, reasons))
        outcome = "REVIEW" if reasons else "MATCHED"
    db.execute("INSERT INTO events(supplier,number,outcome) VALUES (%s,%s,%s)",
               (*key, outcome))
    return outcome


def ingest(path, initialize=False):
    data = json.loads(Path(path).read_text())
    if not isinstance(data, list) or not 1 <= len(data) <= 1000:
        raise ValueError("Expected 1 to 1000 invoices")
    records = [Invoice.model_validate(item) for item in data]
    with connect() as db:
        # Serialize short lab imports, including the initial schema creation.
        db.execute("SELECT pg_advisory_xact_lock(74011)")
        if initialize:
            db.execute(Path("schema.sql").read_text())
            db.execute("GRANT SELECT ON invoices, events TO dashboard")
            if db.execute("SELECT 1 FROM invoices LIMIT 1").fetchone():
                return {"EXISTING": True}
        return dict(Counter(record(db, row) for row in records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", default="sample.json")
    parser.add_argument("--init", action="store_true")
    args = parser.parse_args()
    counts = ingest(args.path, args.init)
    print(json.dumps(counts, sort_keys=True))
    raise SystemExit(2 if counts.get("CONFLICT") else 0)
