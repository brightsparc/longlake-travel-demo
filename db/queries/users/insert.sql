-- The level is only claimed: their manager confirms it.
INSERT INTO users (
    company_id
    ,email
    ,name
    ,location_id
    ,level_claimed
    ,manager_id
) VALUES (
    %(company_id)s
    ,%(email)s
    ,%(name)s
    ,%(location_id)s
    ,%(level)s
    ,%(manager_id)s
)
RETURNING id;
