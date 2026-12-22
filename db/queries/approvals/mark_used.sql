UPDATE approvals
SET used_by = %(booking_id)s
WHERE id = %(approval_id)s;
