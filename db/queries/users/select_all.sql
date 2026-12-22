SELECT
    users.id
    ,users.email
    ,users.name
    ,locations.name AS location
    ,confirmed.title
    ,claimed.title AS claimed_title
    ,users.level_claimed AS claimed_level
    ,managers.name AS manager
FROM users
JOIN locations ON locations.id = users.location_id
LEFT JOIN seniority_levels AS confirmed
    ON confirmed.company_id = users.company_id AND confirmed.level = users.level
LEFT JOIN seniority_levels AS claimed
    ON claimed.company_id = users.company_id AND claimed.level = users.level_claimed
LEFT JOIN users AS managers ON managers.id = users.manager_id
ORDER BY users.name;
