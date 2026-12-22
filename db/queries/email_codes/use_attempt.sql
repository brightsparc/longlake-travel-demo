-- Counts a try at the latest code, and returns the code only while it may still be tried.
UPDATE email_codes
SET attempts = attempts + 1
WHERE id = (
    SELECT latest.id
    FROM email_codes AS latest
    WHERE latest.thread_id = %(thread_id)s
    AND latest.email = %(email)s
    ORDER BY latest.id DESC
    LIMIT 1
)
AND NOT used
AND attempts < 5
AND UUID_EXTRACT_TIMESTAMP(id) > NOW() - INTERVAL '10 minutes'
RETURNING
    id
    ,code_hash;
