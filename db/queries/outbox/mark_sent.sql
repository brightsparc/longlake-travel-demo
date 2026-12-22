UPDATE outbox
SET status = 'sent', attempts = attempts + 1
WHERE id = %(id)s;
