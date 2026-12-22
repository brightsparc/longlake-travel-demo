-- The profile approval save_profile opened, if any: it has no quote.
UPDATE approvals
SET status = 'approved'
WHERE user_id = %(user_id)s
AND quote_id IS NULL
AND status = 'pending';
