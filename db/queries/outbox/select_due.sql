-- Emails ready to send. SKIP LOCKED lets two backends share the work without sending twice.
SELECT
    outbox.id
    ,users.email
    ,outbox.subject
    ,outbox.body
    ,outbox.attempts
FROM outbox
JOIN users ON users.id = outbox.user_id
WHERE outbox.status = 'pending'
AND outbox.channel = 'email'
AND outbox.next_attempt_at <= NOW()
ORDER BY outbox.id
LIMIT 20
FOR UPDATE OF outbox SKIP LOCKED;
