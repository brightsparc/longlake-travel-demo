"""Load the demo data, as the backend does when it starts. Used by make pi-nuke."""

from app.travelagent.settings import TravelSettings
from app.travelagent.store import create_database, seed

database = create_database(TravelSettings().database_url.get_secret_value())
with database, database.connection() as connection:
    seed(connection)
print("seeded")
