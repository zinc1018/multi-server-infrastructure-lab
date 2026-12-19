CREATE TABLE IF NOT EXISTS purchase_orders (
    po text PRIMARY KEY, supplier text NOT NULL,
    ordered integer NOT NULL CHECK (ordered > 0),
    received integer NOT NULL CHECK (received BETWEEN 0 AND ordered),
    unit bigint NOT NULL CHECK (unit > 0)
);
INSERT INTO purchase_orders VALUES
 ('PO-501','NORTH',10,10,12500), ('PO-502','CEDAR',8,6,42500),
 ('PO-503','LAKE',4,4,20000), ('PO-504','NORTH',12,12,7500),
 ('PO-505','CEDAR',5,5,17000), ('PO-506','LAKE',6,6,50000)
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS invoices (
    supplier text NOT NULL, number text NOT NULL, po text NOT NULL,
    payload jsonb NOT NULL, reference_data jsonb, reasons text[] NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (supplier, number)
);
-- One successful full-invoice match per order, even during concurrent imports.
CREATE UNIQUE INDEX IF NOT EXISTS one_match_per_order
ON invoices(po) WHERE cardinality(reasons) = 0;

CREATE TABLE IF NOT EXISTS events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    supplier text NOT NULL, number text NOT NULL,
    outcome text NOT NULL CHECK (outcome IN ('MATCHED','REVIEW','REPLAY','CONFLICT')),
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (supplier,number) REFERENCES invoices(supplier,number)
);
