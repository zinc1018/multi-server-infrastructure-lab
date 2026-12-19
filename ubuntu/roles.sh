#!/bin/sh
set -eu
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -v ON_ERROR_STOP=1 <<'SQL'
\getenv writer IMPORT_PASSWORD
\getenv reader DASHBOARD_PASSWORD
CREATE ROLE importer LOGIN PASSWORD :'writer';
CREATE ROLE dashboard LOGIN PASSWORD :'reader';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO importer;
GRANT USAGE ON SCHEMA public TO dashboard;
SQL
