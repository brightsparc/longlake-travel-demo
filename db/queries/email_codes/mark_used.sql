UPDATE email_codes
SET used = TRUE
WHERE id = %(id)s;
