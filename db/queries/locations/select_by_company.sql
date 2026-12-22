SELECT
    locations.id
    ,locations.name
    ,locations.airport
    ,airports.time_zone
FROM locations
JOIN airports ON airports.code = locations.airport
WHERE locations.company_id = %(company_id)s
ORDER BY locations.name;
