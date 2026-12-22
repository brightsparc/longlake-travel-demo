-- Only the approval's own approver can decide it, and only once.
UPDATE approvals
SET
    status = %(status)s
    ,note = %(note)s
FROM users AS approvers
WHERE approvals.id = %(approval_id)s
AND approvers.id = approvals.approver_id
AND approvers.email = %(approver_email)s
AND approvals.status = 'pending'
RETURNING approvals.id, approvals.user_id, approvals.quote_id, approvers.name AS approver;
