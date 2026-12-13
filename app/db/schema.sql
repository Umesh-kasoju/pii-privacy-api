CREATE TABLE IF NOT EXISTS analyses (
    analysis_id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    input_length INTEGER NOT NULL CHECK (input_length >= 0),
    redacted_text TEXT NOT NULL,
    detections JSONB NOT NULL DEFAULT '[]'::jsonb,
    model_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    sensitivity_profile TEXT NOT NULL DEFAULT 'balanced',
    risk_thresholds JSONB NOT NULL DEFAULT '{}'::jsonb
);

ALTER TABLE analyses ADD COLUMN IF NOT EXISTS sensitivity_profile TEXT NOT NULL DEFAULT 'balanced';
ALTER TABLE analyses ADD COLUMN IF NOT EXISTS risk_thresholds JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE INDEX IF NOT EXISTS analyses_created_at_idx ON analyses (created_at DESC);
