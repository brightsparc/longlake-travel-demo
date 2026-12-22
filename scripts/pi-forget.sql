-- make pi-forget: sign out of make pi (thread pi-local) and delete the user it was signed in as,
-- with their trips, quotes, bookings, approvals and messages. The next `make pi` onboards from
-- the start: email, code, then office, level and manager.
-- Managers can't be forgotten: their reports and approvals need them.
BEGIN;

CREATE TEMP TABLE gone ON COMMIT DROP AS
SELECT user_id AS id FROM threads WHERE id = 'pi-local' AND user_id IS NOT NULL;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM users
        WHERE manager_id IN (SELECT id FROM gone)
        OR (id IN (SELECT id FROM gone) AND 'approver' = ANY(roles))
    ) THEN
        RAISE EXCEPTION 'that user is a manager; use make pi-signout instead';
    END IF;
END $$;

CREATE TEMP TABLE gone_quotes ON COMMIT DROP AS
SELECT id FROM quotes WHERE user_id IN (SELECT id FROM gone);

CREATE TEMP TABLE gone_trips ON COMMIT DROP AS
SELECT trip_requests.id
FROM trip_requests
JOIN threads ON threads.id = trip_requests.thread_id
WHERE threads.user_id IN (SELECT id FROM gone);

DELETE FROM outbox WHERE user_id IN (SELECT id FROM gone);
DELETE FROM approvals
WHERE user_id IN (SELECT id FROM gone) OR quote_id IN (SELECT id FROM gone_quotes);
UPDATE bookings SET replaces = NULL WHERE quote_id IN (SELECT id FROM gone_quotes);
DELETE FROM bookings WHERE quote_id IN (SELECT id FROM gone_quotes);
DELETE FROM quotes WHERE id IN (SELECT id FROM gone_quotes);
DELETE FROM trip_request_versions WHERE trip_request_id IN (SELECT id FROM gone_trips);
DELETE FROM trip_requests WHERE id IN (SELECT id FROM gone_trips);
DELETE FROM identities WHERE user_id IN (SELECT id FROM gone);
UPDATE threads SET user_id = NULL WHERE user_id IN (SELECT id FROM gone);
DELETE FROM email_codes WHERE thread_id = 'pi-local';
DELETE FROM utterances WHERE thread_id = 'pi-local';
DELETE FROM users WHERE id IN (SELECT id FROM gone);

COMMIT;
