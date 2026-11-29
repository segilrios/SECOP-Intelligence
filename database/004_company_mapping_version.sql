-- A changed interpretation of identical source bytes creates a new version.
ALTER TABLE secop.company_snapshot ADD COLUMN IF NOT EXISTS mapping_hash text NOT NULL DEFAULT 'legacy-v1';
ALTER TABLE secop.company_snapshot DROP CONSTRAINT IF EXISTS company_snapshot_sha256_key;
CREATE UNIQUE INDEX IF NOT EXISTS company_snapshot_source_mapping_idx ON secop.company_snapshot(sha256, mapping_hash);
