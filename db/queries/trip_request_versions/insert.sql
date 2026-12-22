INSERT INTO trip_request_versions (
    trip_request_id
    ,version
    ,request
) VALUES (
    %(trip_request_id)s
    ,%(version)s
    ,%(request)s
);
