import logging
from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
import psycopg
from storage import connect

app = FastAPI(title="Invoice reconciliation lab", version="2.0.0")


@app.exception_handler(psycopg.Error)
async def unavailable(request, error):
    logging.warning("Database unavailable on %s (%s)", request.url.path, type(error).__name__)
    return JSONResponse({"status": "unavailable"}, status_code=503)


@app.get("/api/live")
def live():
    return {"status": "alive"}


@app.get("/api/health")
def health():
    with connect() as db:
        db.execute("SELECT number FROM invoices LIMIT 1")
        db.execute("SELECT id FROM events LIMIT 1")
    return {"status": "healthy"}


@app.get("/api/hello")
def hello():
    return {"message": "Hello from FastAPI!", "service": "docker-lab"}


@app.get("/api/invoices")
def worklist(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with connect() as db:
        rows = db.execute("""
            SELECT payload, reference_data AS purchase_order, reasons, recorded_at,
                   CASE WHEN cardinality(reasons)=0 THEN 'Matched' ELSE 'Review' END AS status,
                   audit.attempts, audit.conflicts
            FROM invoices i JOIN (
                SELECT supplier,number,count(*) AS attempts,
                       count(*) FILTER (WHERE outcome='CONFLICT') AS conflicts
                FROM events GROUP BY supplier,number
            ) audit USING (supplier,number)
            ORDER BY cardinality(reasons) DESC, i.number, i.supplier
        """).fetchall()
    return [{**row.pop("payload"), **row} for row in rows]
