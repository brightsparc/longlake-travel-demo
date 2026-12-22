-- Only their manager can confirm the level they claimed at onboarding.
UPDATE users
SET
    level = users.level_claimed
    ,level_claimed = NULL
FROM users AS managers
WHERE users.id = %(user_id)s
AND managers.id = users.manager_id
AND managers.email = %(manager_email)s
AND users.level_claimed = %(level)s
RETURNING users.id;
