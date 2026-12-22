"""Who a conversation's traveller is, and setting up a new one (spec §3.4)."""

import hashlib
import secrets
from collections.abc import Callable
from typing import Any
from uuid import UUID

from psycopg.rows import DictRow

from app.travelagent.store import Rows, query

type SendMail = Callable[[str, str, str], None]

CODES_PER_HOUR = 5


def _refused(status: str, reason: str, next_step: str) -> dict[str, Any]:
    return {"status": status, "reason": reason, "next": next_step}


def traveller(connection: Rows, thread: str) -> DictRow | None:
    return connection.execute(query("users/select_by_thread"), {"thread_id": thread}).fetchone()


def _verified_company(connection: Rows, thread: str) -> tuple[str, DictRow] | None:
    """The address the thread verified, and its company."""
    verified = connection.execute(
        query("email_codes/select_verified"), {"thread_id": thread}
    ).fetchone()
    if not verified:
        return None
    company = _company(connection, verified["email"])
    return (verified["email"], company) if company else None


def supported(connection: Rows) -> str:
    """Which addresses can sign in, in words: "Acme (@acme.example)"."""
    rows = connection.execute(query("companies/select_all")).fetchall()
    return ", ".join(f"{row['name']} (@{row['email_domain']})" for row in rows)


def _company(connection: Rows, email: str) -> DictRow | None:
    domain = email.rpartition("@")[2]
    return connection.execute(query("companies/select_by_domain"), {"domain": domain}).fetchone()


def not_known(connection: Rows, thread: str) -> dict[str, Any]:
    """What to answer a tool call from a conversation with no traveller yet."""
    if _verified_company(connection, thread):
        return _refused(
            "profile_required", "they have no profile yet", "call onboarding_options, then save one"
        )
    return _refused("identity_required", "the traveller isn't known", "verify their work email")


def _hash(thread: str, code: str) -> str:
    return hashlib.sha256(f"{thread}:{code}".encode()).hexdigest()


def verify_identity(connection: Rows, thread: str, email: str, send: SendMail) -> dict[str, Any]:
    email = email.strip().lower()
    if not _company(connection, email):
        return _refused(
            "denied",
            f"only these companies are set up with Longlake: {supported(connection)}",
            "say which addresses work, and ask for one of those; don't retry this address",
        )
    recent = connection.execute(query("email_codes/count_recent"), {"email": email}).fetchone()
    if recent and recent["n"] >= CODES_PER_HOUR:
        return _refused("denied", "too many codes were sent to that address", "try in an hour")
    code = f"{secrets.randbelow(1_000_000):06}"
    connection.execute(query("threads/upsert"), {"thread_id": thread, "channel": "web"})
    connection.execute(
        query("email_codes/insert"),
        {"thread_id": thread, "email": email, "code_hash": _hash(thread, code)},
    )
    send(
        email,
        f"{code} is your Longlake travel code",
        f"Your code is {code}. It works for 10 minutes, in the chat that asked for it.\n\n"
        "If you didn't ask for it, ignore this email.",
    )
    return {"status": "ok", "next": "ask for the six-digit code, then call confirm_identity"}


def confirm_identity(connection: Rows, thread: str, email: str, code: str) -> dict[str, Any]:
    email = email.strip().lower()
    sent = connection.execute(
        query("email_codes/use_attempt"), {"thread_id": thread, "email": email}
    ).fetchone()
    if not sent or not secrets.compare_digest(sent["code_hash"], _hash(thread, code.strip())):
        return _refused(
            "identity_required",
            "that code is wrong, expired, or was tried too often",
            "ask them to check it, or send a new one with verify_identity",
        )
    user = connection.execute(query("users/select_by_email"), {"email": email}).fetchone()
    if user and not _link(connection, thread, user["id"]):
        return _refused(
            "denied", "this conversation belongs to someone else", "ask them to start a new one"
        )
    connection.execute(query("email_codes/mark_used"), {"id": sent["id"]})
    known = traveller(connection, thread)
    return _profile(known) if known else not_known(connection, thread)


def _link(connection: Rows, thread: str, user_id: UUID) -> bool:
    linked = connection.execute(
        query("threads/link_user"), {"thread_id": thread, "user_id": user_id}
    )
    return linked.rowcount == 1


def _profile(user: DictRow) -> dict[str, Any]:
    fields = ("name", "title", "location", "time_zone", "manager")
    return {"status": "ok", "user": {field: user[field] for field in fields}}


def _options(connection: Rows, company_id: str) -> dict[str, list[DictRow]]:
    company = {"company_id": company_id}
    return {
        "locations": connection.execute(query("locations/select_by_company"), company).fetchall(),
        "seniority": connection.execute(
            query("seniority_levels/select_by_company"), company
        ).fetchall(),
        "approvers": [
            {"id": str(row["id"]), "name": row["name"]}
            for row in connection.execute(query("users/select_approvers"), company)
        ],
    }


def onboarding_options(connection: Rows, thread: str) -> dict[str, Any]:
    if not (verified := _verified_company(connection, thread)):
        return not_known(connection, thread)
    return {"status": "ok", **_options(connection, verified[1]["id"])}


def save_profile(
    connection: Rows, thread: str, name: str, location_id: str, level: int, manager_id: str
) -> dict[str, Any]:
    if traveller(connection, thread):
        return _refused("denied", "they already have a profile", "their manager can change it")
    if not (verified := _verified_company(connection, thread)):
        return not_known(connection, thread)
    email, company = verified
    options = _options(connection, company["id"])
    if (
        not name.strip()
        or location_id not in {row["id"] for row in options["locations"]}
        or level not in {row["level"] for row in options["seniority"]}
        or manager_id not in {row["id"] for row in options["approvers"]}
    ):
        return _refused("denied", "that isn't one of the options", "use onboarding_options")
    user = connection.execute(
        query("users/insert"),
        {
            "company_id": company["id"],
            "email": email,
            "name": name.strip(),
            "location_id": location_id,
            "level": level,
            "manager_id": manager_id,
        },
    ).fetchone()
    assert user
    _link(connection, thread, user["id"])
    # The manager confirms the level.
    connection.execute(
        query("approvals/insert"),
        {
            "user_id": user["id"],
            "approver_id": manager_id,
            "trip_request_id": None,
            "quote_id": None,
            "reasons": "[]",
            "replaces": None,
        },
    )
    saved = traveller(connection, thread)
    assert saved
    claimed = next(row["title"] for row in options["seniority"] if row["level"] == level)
    return {
        **_profile(saved),
        "note": f"{saved['manager']} must confirm they are {claimed}. "
        f"Until then the {saved['title']} policy applies.",
    }
