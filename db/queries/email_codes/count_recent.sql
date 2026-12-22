SELECT COUNT(*) AS n
FROM email_codes
WHERE email = %(email)s
AND UUID_EXTRACT_TIMESTAMP(id) > NOW() - INTERVAL '1 hour';
