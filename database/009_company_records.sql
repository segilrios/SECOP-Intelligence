-- Preserve each source sheet record as part of the same versioned snapshot.
CREATE TABLE IF NOT EXISTS secop.company_record (
    version uuid NOT NULL REFERENCES secop.company_snapshot(version),
    section text NOT NULL,
    record_id text NOT NULL,
    payload jsonb NOT NULL,
    PRIMARY KEY (version, section, record_id)
);
GRANT SELECT, INSERT ON secop.company_record TO secop_ingest;
