UPDATE bookings
SET status = 'cancelled'
    ,cancelled_by = %(cancelled_by)s
    ,cancel_reason = %(reason)s
WHERE id = %(booking_id)s
AND status = 'booked';
