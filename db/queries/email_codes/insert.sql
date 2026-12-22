INSERT INTO email_codes (
    thread_id
    ,email
    ,code_hash
) VALUES (
    %(thread_id)s
    ,%(email)s
    ,%(code_hash)s
);
