import os
import psycopg
from psycopg.rows import dict_row


def connect():
    return psycopg.connect(host=os.getenv("PGHOST", "db"), dbname="lab",
                           user=os.environ["PGUSER"], password=os.environ["PGPASSWORD"],
                           connect_timeout=3, options="-c statement_timeout=4000",
                           row_factory=dict_row)
