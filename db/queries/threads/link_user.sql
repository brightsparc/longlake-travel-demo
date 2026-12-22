-- A thread that has a traveller never changes to another one: its trips would go with it.
UPDATE threads
SET user_id = %(user_id)s
WHERE id = %(thread_id)s
AND (user_id IS NULL OR user_id = %(user_id)s);
