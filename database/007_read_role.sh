#!/bin/sh
set -eu
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=ON_ERROR_STOP=1 \
  --set=read_password="$READ_DB_PASSWORD" <<'SQL'
CREATE ROLE secop_read LOGIN PASSWORD :'read_password';
GRANT USAGE ON SCHEMA secop TO secop_read;
GRANT SELECT ON secop.alert TO secop_read;
SQL
