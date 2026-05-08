-- Knowledge sources registry and priority alignment.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS knowledge_sources (
    id UUID PRIMARY KEY,
    org_id UUID NOT NULL REFERENCES organizations(id),
    type TEXT CHECK (type IN ('pdf', 'doc', 'url', 'wiki')) NOT NULL,
    source_uri TEXT NOT NULL,
    version TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

ALTER TABLE employee_knowledge
    ADD COLUMN IF NOT EXISTS knowledge_source_id UUID REFERENCES knowledge_sources(id);

ALTER TABLE employee_knowledge
    ADD COLUMN IF NOT EXISTS priority INTEGER DEFAULT 0;

ALTER TABLE employee_knowledge_chunks
    ADD COLUMN IF NOT EXISTS knowledge_source_id UUID REFERENCES knowledge_sources(id);
