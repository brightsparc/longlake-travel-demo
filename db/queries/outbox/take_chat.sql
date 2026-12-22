-- The thread's traveller's chat messages, taken once: whoever asks first delivers them.
UPDATE outbox
SET status = 'sent', attempts = attempts + 1
WHERE outbox.id IN (
    SELECT outbox.id
    FROM outbox
    JOIN threads ON threads.user_id = outbox.user_id
    WHERE threads.id = %(thread)s
    AND outbox.channel = 'chat'
    AND outbox.status = 'pending'
    FOR UPDATE OF outbox SKIP LOCKED
)
RETURNING outbox.id, outbox.body;
