-- Metadata only, no file contents (no BYTEA column).
CREATE TABLE IF NOT EXISTS files (
    id UUID PRIMARY KEY,
    original_name TEXT NOT NULL,
    object_key TEXT NOT NULL UNIQUE,
    content_type TEXT NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0),
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
