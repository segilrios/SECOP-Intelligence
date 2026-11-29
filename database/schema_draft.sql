-- Borrador PostgreSQL, revisar migraciones y roles antes de ejecutar. No contiene datos reales.
CREATE SCHEMA IF NOT EXISTS secop;
SET search_path TO secop,public;
CREATE TABLE IF NOT EXISTS ingestion_batch (
 batch_id uuid PRIMARY KEY, dataset text NOT NULL, source_path text NOT NULL,
 sha256 text NOT NULL, status text NOT NULL CHECK(status IN ('running','succeeded','failed','rejected')),
 manifest jsonb NOT NULL DEFAULT '{}', created_at timestamptz NOT NULL DEFAULT now(),
 completed_at timestamptz, UNIQUE(dataset,sha256));
CREATE TABLE IF NOT EXISTS checkpoint (
 dataset text NOT NULL, window_key text NOT NULL, cursor_value jsonb NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(dataset,window_key));
CREATE TABLE IF NOT EXISTS secop_process (
 process_id text PRIMARY KEY, portfolio_id text, reference text, entity_id text, entity_name text,
 region text, city text, title text, description text, modality text, contract_type text,
 unspsc text[], budget_cop numeric(20,2), phase text, status text,
 published_at timestamptz, updated_at timestamptz, deadline_at timestamptz, source_url text,
 batch_id uuid REFERENCES ingestion_batch, raw jsonb NOT NULL, retrieved_at timestamptz NOT NULL);
CREATE INDEX IF NOT EXISTS process_portfolio_idx ON secop_process(portfolio_id);
CREATE INDEX IF NOT EXISTS process_deadline_idx ON secop_process(deadline_at);
CREATE TABLE IF NOT EXISTS secop_contract (
 contract_id text PRIMARY KEY, purchase_process_id text, supplier_id text, supplier_name text,
 entity_name text, description text, amount_cop numeric(20,2), signed_at timestamptz,
 status text, unspsc text[], source_url text, batch_id uuid REFERENCES ingestion_batch,
 raw jsonb NOT NULL, retrieved_at timestamptz NOT NULL);
CREATE INDEX IF NOT EXISTS contract_process_idx ON secop_contract(purchase_process_id);
-- Sin FK entre portafolio y compra hasta validar cardinalidad y cobertura.
CREATE TABLE IF NOT EXISTS secop_offer (
 offer_key text PRIMARY KEY, process_ref text NOT NULL, supplier_id text, submitted_price numeric(20,2),
 submitted_at timestamptz, award_label boolean, label_source text, preaward_features jsonb,
 batch_id uuid REFERENCES ingestion_batch, raw jsonb NOT NULL,
 CHECK(award_label IS NULL OR label_source IS NOT NULL));
CREATE TABLE IF NOT EXISTS company_snapshot (
 version uuid PRIMARY KEY, sha256 text UNIQUE NOT NULL, source_file text NOT NULL,
 imported_at timestamptz NOT NULL DEFAULT now(), status text NOT NULL CHECK(status IN ('valid','superseded','rejected')));
CREATE UNIQUE INDEX IF NOT EXISTS one_active_snapshot ON company_snapshot(status) WHERE status='valid';
CREATE TABLE IF NOT EXISTS inventory_item (
 version uuid REFERENCES company_snapshot, sku text, description text NOT NULL, unit text,
 qty_available numeric(20,4), unit_cost_cop numeric(20,4), as_of date,
 PRIMARY KEY(version,sku), CHECK(qty_available>=0), CHECK(unit_cost_cop>=0));
CREATE TABLE IF NOT EXISTS cash_event (
 version uuid REFERENCES company_snapshot, event_id text, event_date date NOT NULL,
 amount_signed_cop numeric(20,2) NOT NULL, kind text NOT NULL CHECK(kind IN ('actual','projected','opening_balance')),
 description text, PRIMARY KEY(version,event_id));
CREATE TABLE IF NOT EXISTS source_document (
 document_id uuid PRIMARY KEY, process_id text REFERENCES secop_process, sha256 text NOT NULL,
 file_path text NOT NULL, version integer NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), status text NOT NULL,
 UNIQUE(process_id,sha256));
CREATE TABLE IF NOT EXISTS historical_indicator (
 indicator_id uuid PRIMARY KEY, cohort jsonb NOT NULL, filters jsonb NOT NULL, metrics jsonb NOT NULL,
 n integer NOT NULL CHECK(n>=0), missing jsonb NOT NULL, record_ids jsonb NOT NULL,
 as_of timestamptz NOT NULL, method_version text NOT NULL);
CREATE TABLE IF NOT EXISTS model_registry (
 model_version text PRIMARY KEY, status text NOT NULL, artifact_path text, artifact_hash text,
 trained_until timestamptz, metrics jsonb NOT NULL, limitations jsonb NOT NULL, manifest jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS job (
 job_id uuid PRIMARY KEY, owner_session uuid, kind text NOT NULL, status text NOT NULL,
 idempotency_key text UNIQUE NOT NULL, progress jsonb NOT NULL DEFAULT '{}',
 result jsonb, error jsonb, created_at timestamptz DEFAULT now(), updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS evidence (
 evidence_id uuid PRIMARY KEY, request_id uuid NOT NULL, owner_session uuid,
 tool text NOT NULL, source text NOT NULL, retrieved_at timestamptz NOT NULL, payload jsonb NOT NULL);
CREATE INDEX IF NOT EXISTS evidence_request_idx ON evidence(request_id);
CREATE TABLE IF NOT EXISTS proposal_draft (
 proposal_id uuid NOT NULL, version integer NOT NULL CHECK(version>0), process_id text REFERENCES secop_process,
 owner_session uuid, company_version uuid REFERENCES company_snapshot, document_version text,
 status text NOT NULL CHECK(status IN ('partial','ready_review','stale','approved')),
 content_hash text NOT NULL, content jsonb NOT NULL, created_at timestamptz DEFAULT now(),
 PRIMARY KEY(proposal_id,version));
CREATE TABLE IF NOT EXISTS alert (
 alert_id uuid PRIMARY KEY, process_id text REFERENCES secop_process, kind text NOT NULL,
 version_key text NOT NULL, priority text NOT NULL, status text NOT NULL, payload jsonb NOT NULL,
 created_at timestamptz DEFAULT now(), UNIQUE(process_id,kind,version_key));
CREATE TABLE IF NOT EXISTS pending_action (
 action_id uuid PRIMARY KEY, session_id uuid NOT NULL, proposal_id uuid NOT NULL, version integer NOT NULL,
 content_hash text NOT NULL, action_type text NOT NULL, status text NOT NULL CHECK(status IN ('pending','consumed','expired','invalidated')),
 expires_at timestamptz NOT NULL, created_at timestamptz DEFAULT now(),
 FOREIGN KEY(proposal_id,version) REFERENCES proposal_draft);
CREATE TABLE IF NOT EXISTS approved_proposal (
 receipt_id uuid PRIMARY KEY, action_id uuid UNIQUE REFERENCES pending_action NOT NULL,
 session_id uuid NOT NULL, proposal_id uuid NOT NULL, version integer NOT NULL,
 idempotency_key uuid UNIQUE NOT NULL, content_hash text NOT NULL, snapshot jsonb NOT NULL,
 persisted_at timestamptz NOT NULL DEFAULT now(), UNIQUE(proposal_id,version),
 FOREIGN KEY(proposal_id,version) REFERENCES proposal_draft);
-- Implementar auditoría, RLS/roles, procedimiento de confirmación y vistas en migraciones T01/T06.
-- No ejecutar aprobación con INSERT arbitrario del LLM; transacción y autorización obligatorias.
