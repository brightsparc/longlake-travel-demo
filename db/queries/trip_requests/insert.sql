INSERT INTO trip_requests (thread_id)
VALUES (%(thread_id)s)
RETURNING id;
