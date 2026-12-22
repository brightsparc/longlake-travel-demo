SELECT
    level
    ,title
FROM seniority_levels
WHERE company_id = %(company_id)s
ORDER BY level;
