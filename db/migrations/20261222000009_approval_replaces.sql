-- migrate:up
-- An approval for a rebook names the booking it replaces, so whoever books it once approved
-- (the approval watcher) replaces that booking instead of adding a second one.
ALTER TABLE approvals ADD COLUMN replaces uuid REFERENCES bookings;

-- migrate:down
ALTER TABLE approvals DROP COLUMN replaces;
