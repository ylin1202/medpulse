-- Full-text search column and index for factcheck_vectors.
-- Used by scripts/init_db.py; can also be applied to an existing database. Safe to rerun.
ALTER TABLE factcheck_vectors
    ADD COLUMN IF NOT EXISTS search_vector tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('english', COALESCE(claim, '')), 'A') ||
        setweight(to_tsvector('english', COALESCE(explanation, '')), 'D')
    ) STORED;

CREATE INDEX IF NOT EXISTS idx_factcheck_vectors_search_vector
    ON factcheck_vectors USING gin (search_vector);
