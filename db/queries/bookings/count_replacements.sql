SELECT COUNT(*) AS n
FROM bookings
WHERE replaces = %(booking_id)s;
