-- Takes back a request that hasn't been used. After this nobody can approve or book it.
UPDATE approvals
SET status = 'withdrawn'
WHERE id = %(approval_id)s
AND user_id = %(user_id)s
AND used_by IS NULL
AND status IN ('pending', 'approved')
RETURNING id;
