-- migrate:up
-- The chat server records both sides, so the judge can tell what "book that one" refers to.
ALTER TABLE utterances ADD COLUMN speaker text NOT NULL DEFAULT 'traveller'
    CHECK (speaker IN ('traveller', 'agent'));

-- migrate:down
ALTER TABLE utterances DROP COLUMN speaker;
