#!/bin/sh
# Runs once during PostgreSQL initialization. Passwords are psql-quoted values.
set -eu
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=ON_ERROR_STOP=1 \
  --set=n8n_password="$N8N_DB_PASSWORD" --set=ingest_password="$INGEST_DB_PASSWORD" <<'SQL'
CREATE ROLE n8n_user LOGIN PASSWORD :'n8n_password';
CREATE ROLE secop_ingest LOGIN PASSWORD :'ingest_password';
CREATE ROLE secop_approver NOLOGIN;
GRANT USAGE ON SCHEMA secop TO secop_ingest, secop_approver;
GRANT SELECT, INSERT, UPDATE ON secop.company_snapshot TO secop_ingest;
GRANT INSERT ON secop.inventory_item, secop.cash_event TO secop_ingest;
GRANT SELECT, UPDATE ON secop.proposal_draft, secop.pending_action TO secop_ingest;
GRANT EXECUTE ON FUNCTION secop.confirm_proposal(uuid, uuid, uuid, integer, text, boolean, uuid) TO secop_approver;
CREATE DATABASE n8n OWNER n8n_user;
SQL
