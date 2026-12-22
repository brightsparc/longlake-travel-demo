-- A quote's flight, for telling the traveller about it.
SELECT
    flights.flight
    ,flights.origin
    ,flights.destination
    ,quotes.departs_on
    ,quotes.cabin
    ,quotes.total_cents
FROM quotes
JOIN flights ON flights.id = quotes.flight_id
WHERE quotes.id = %(quote_id)s;
