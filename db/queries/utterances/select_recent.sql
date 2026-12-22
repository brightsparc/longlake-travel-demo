SELECT
    UUID_EXTRACT_TIMESTAMP(id) AS said_at
    ,speaker
    ,text
FROM utterances
WHERE thread_id = %(thread_id)s
ORDER BY id DESC
LIMIT 50;
