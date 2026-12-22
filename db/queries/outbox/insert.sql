INSERT INTO outbox (
    user_id
    ,channel
    ,subject
    ,body
) VALUES (
    %(user_id)s
    ,%(channel)s
    ,%(subject)s
    ,%(body)s
);
