INSERT INTO policy_decisions (
    thread_id
    ,action
    ,outcome
    ,request
    ,rules
    ,judgement
) VALUES (
    %(thread_id)s
    ,%(action)s
    ,%(outcome)s
    ,%(request)s
    ,%(rules)s
    ,%(judgement)s
);
