-- Clear the fares before loading them again, so a fare dropped from flights.json goes too.
DELETE FROM fares;
