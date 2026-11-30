#!/bin/sh
set -eu
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=ON_ERROR_STOP=1 \
  --set=approval_password="$APPROVAL_DB_PASSWORD" <<'SQL'
CREATE TABLE IF NOT EXISTS secop.approval_session (
    session_id uuid PRIMARY KEY,
    token_hash text NOT NULL,
    credential_version text NOT NULL,
    expires_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS secop.approval_login_guard (
    identity text PRIMARY KEY,
    failures integer NOT NULL DEFAULT 0,
    blocked_until timestamptz
);
INSERT INTO secop.approval_login_guard(identity) VALUES ('local') ON CONFLICT DO NOTHING;
SQL
if [ -z "$APPROVAL_DB_PASSWORD" ]; then
  echo 'Approval database role omitted until configured.'
else
  psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=ON_ERROR_STOP=1 \
    --set=approval_password="$APPROVAL_DB_PASSWORD" <<'SQL'
SELECT format('CREATE ROLE secop_confirm LOGIN PASSWORD %L', :'approval_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'secop_confirm')\gexec
GRANT secop_approver TO secop_confirm;
GRANT USAGE ON SCHEMA secop TO secop_confirm;
GRANT SELECT ON secop.company_snapshot, secop.secop_process, secop.source_document TO secop_confirm;
GRANT SELECT, INSERT ON secop.proposal_draft TO secop_confirm;
GRANT SELECT, INSERT ON secop.pending_action TO secop_confirm;
GRANT SELECT ON secop.approved_proposal TO secop_confirm;
GRANT SELECT, INSERT, UPDATE ON secop.approval_session, secop.approval_login_guard TO secop_confirm;
GRANT DELETE ON secop.approval_session TO secop_confirm;
SQL
fi
