INSERT INTO threads (
    id
    ,channel
) VALUES (
    %(thread_id)s
    ,%(channel)s
)
ON CONFLICT (id) DO NOTHING;
