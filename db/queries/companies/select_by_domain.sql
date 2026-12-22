SELECT
    id
    ,name
FROM companies
WHERE email_domain = %(domain)s;
