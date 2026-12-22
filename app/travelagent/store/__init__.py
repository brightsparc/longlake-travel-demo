"""The Postgres store. The schema is in db/migrations, and the queries in db/queries/<table>."""

from functools import cache
from pathlib import Path
from typing import Any

from psycopg import Connection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool

type Rows = Connection[DictRow]
type Database = ConnectionPool[Rows]

_QUERIES = Path(__file__).parents[3] / "db" / "queries"
_SEED = Path(__file__).parent / "seed.sql"
_FLIGHTS = Path(__file__).parent.parent / "airline" / "fixtures" / "flights.json"


def create_database(url: str) -> Database:
    """A pool of connections, each used as one transaction. The caller opens and closes it."""
    kwargs: dict[str, Any] = {"row_factory": dict_row}
    return ConnectionPool(
        url,
        connection_class=Connection[DictRow],
        kwargs=kwargs,
        min_size=1,
        max_size=10,
        open=False,
    )


@cache
def query(name: str) -> bytes:
    """The SQL in db/queries/<name>.sql. Its parameters are written %(name)s."""
    return (_QUERIES / f"{name}.sql").read_bytes()


def seed(connection: Connection[DictRow]) -> None:
    """Load the demo data. Flights follow flights.json; everything else is only added."""
    connection.execute(_SEED.read_bytes())
    schedule = {"schedule": _FLIGHTS.read_text()}
    connection.execute(query("flights/upsert"), schedule)
    connection.execute(query("fares/delete_all"))
    connection.execute(query("fares/insert_all"), schedule)
