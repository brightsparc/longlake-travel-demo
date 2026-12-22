-- Who is booked on a flight on a day, to tell them it changed.
SELECT
    bookings.id
    ,bookings.pnr
    ,quotes.user_id
    ,flights.flight
    ,flights.origin
    ,flights.destination
    ,flights.depart_local
FROM bookings
JOIN quotes ON quotes.id = bookings.quote_id
JOIN flights ON flights.id = quotes.flight_id
WHERE quotes.flight_id = %(flight_id)s
AND quotes.departs_on = %(departs_on)s
AND bookings.status = 'booked';
