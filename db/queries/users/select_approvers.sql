SELECT
    id
    ,name
FROM users
WHERE company_id = %(company_id)s
AND 'approver' = ANY(roles)
ORDER BY name;
