"""Sends what's waiting in the outbox (spec §6).

Whatever needs telling (a booking, later an approval or a disruption) is written to the outbox
in the same transaction as the change itself, so a message exists exactly when the change does.
This loop sends it, and retries on its own if the mail server is down.
"""

import asyncio
import logging

from app.travelagent import mail
from app.travelagent.settings import TravelSettings
from app.travelagent.store import Database, query

log = logging.getLogger(__name__)

INTERVAL_SECONDS = 3


def send_due(settings: TravelSettings, database: Database) -> int:
    """Send every email that is due. Returns how many were sent."""
    sent = 0
    with database.connection() as connection:
        for row in connection.execute(query("outbox/select_due")).fetchall():
            try:
                mail.send(settings, row["email"], row["subject"], row["body"])
            except OSError as error:
                log.warning("outbox %s: %s; will retry", row["id"], error)
                connection.execute(query("outbox/mark_retry"), {"id": row["id"]})
            else:
                connection.execute(query("outbox/mark_sent"), {"id": row["id"]})
                sent += 1
    return sent


async def run(settings: TravelSettings, database: Database) -> None:
    while True:
        try:
            await asyncio.to_thread(send_due, settings, database)
        except Exception:
            log.exception("the outbox could not be read")
        await asyncio.sleep(INTERVAL_SECONDS)
