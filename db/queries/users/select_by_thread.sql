-- The thread's traveller. Until their manager confirms a level, the company's lowest applies.
SELECT
    users.id
    ,users.company_id
    ,users.name
    ,users.level
    ,users.level_claimed
    ,seniority_levels.title
    ,seniority_levels.max_cabin
    ,seniority_levels.budget_cents
    ,locations.name AS location
    ,airports.time_zone
    ,managers.id AS manager_id
    ,managers.name AS manager
FROM threads
JOIN users ON users.id = threads.user_id
JOIN locations ON locations.id = users.location_id
JOIN airports ON airports.code = locations.airport
JOIN seniority_levels
    ON seniority_levels.company_id = users.company_id
    AND seniority_levels.level = COALESCE(users.level, (
        SELECT MIN(lowest.level)
        FROM seniority_levels AS lowest
        WHERE lowest.company_id = users.company_id
    ))
LEFT JOIN users AS managers ON managers.id = users.manager_id
WHERE threads.id = %(thread_id)s;
