-- The address this thread proved it can read.
SELECT email
FROM email_codes
WHERE thread_id = %(thread_id)s
AND used
ORDER BY id DESC
LIMIT 1;
