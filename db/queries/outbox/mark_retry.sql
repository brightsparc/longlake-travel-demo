-- Back off a minute per attempt; give up after five.
UPDATE outbox
SET
    attempts = attempts + 1
    ,status = CASE WHEN attempts + 1 >= 5 THEN 'failed' ELSE 'pending' END
    ,next_attempt_at = NOW() + (attempts + 1) * INTERVAL '1 minute'
WHERE id = %(id)s;
