-- The latest version of one of the traveller's trips. Locks the trip, so versions don't collide.
SELECT
    trip_requests.id
    ,versions.version
    ,versions.request
FROM trip_requests
JOIN threads ON threads.id = trip_requests.thread_id
JOIN LATERAL (
    SELECT
        trip_request_versions.version
        ,trip_request_versions.request
    FROM trip_request_versions
    WHERE trip_request_versions.trip_request_id = trip_requests.id
    ORDER BY trip_request_versions.version DESC
    LIMIT 1
) AS versions ON TRUE
WHERE trip_requests.id = %(trip_request_id)s
AND threads.user_id = %(user_id)s
FOR UPDATE OF trip_requests;
