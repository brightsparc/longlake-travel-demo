"""What the agent host calls: /internal, with AGENT_SERVICE_TOKEN."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.travelagent.identity import onboarding
from app.travelagent.store import Database, query
from app.travelagent.tokens import is_service


def require_service_token(request: Request) -> None:
    if not is_service(request.app.state.travel_settings, request.headers.get("authorization")):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "A valid service token is required")


router = APIRouter(
    prefix="/internal", tags=["internal"], dependencies=[Depends(require_service_token)]
)


class Thread(BaseModel):
    channel: str
    thread: str


class Utterance(Thread):
    speaker: Literal["traveller", "agent"] = "traveller"
    text: str


class WhoamiResponse(BaseModel):
    status: Literal["known", "onboarding_unfinished", "unknown"]
    # One line for the agent's system prompt (spec §2).
    summary: str
    time_zone: str | None = None
    locale: str | None = None


@router.post("/whoami")
def whoami(body: Thread, request: Request) -> WhoamiResponse:
    database: Database = request.app.state.database
    with database.connection() as connection:
        if user := onboarding.traveller(connection, body.thread):
            return WhoamiResponse(
                status="known",
                summary=f"Traveller: {user['name']}, {user['title']}, {user['location']}",
                time_zone=user["time_zone"],
            )
        if onboarding.not_known(connection, body.thread)["status"] == "profile_required":
            return WhoamiResponse(
                status="onboarding_unfinished",
                summary="Traveller: email verified, but no profile yet. "
                "Carry on with the onboarding skill at step 2.",
            )
        companies = onboarding.supported(connection)
    return WhoamiResponse(
        status="unknown",
        summary="Traveller: not known yet. Start with the onboarding skill before anything else: "
        f"ask for their work email, at one of {companies}.",
    )


@router.post("/utterances", status_code=status.HTTP_204_NO_CONTENT)
def record_utterance(body: Utterance, request: Request) -> None:
    """Keep what was said in the chat, for the judge. The agent has no way to call this."""
    database: Database = request.app.state.database
    with database.connection() as connection:
        connection.execute(
            query("threads/upsert"), {"thread_id": body.thread, "channel": body.channel}
        )
        connection.execute(
            query("utterances/insert"),
            {"thread_id": body.thread, "speaker": body.speaker, "text": body.text},
        )


class Messages(BaseModel):
    # What the chat server hands the agent as new turns: approval decisions, disruptions.
    messages: list[str]


@router.post("/messages")
def take_messages(body: Thread, request: Request) -> Messages:
    """The thread's traveller's waiting chat messages, oldest first. Each is handed out once."""
    database: Database = request.app.state.database
    with database.connection() as connection:
        rows = connection.execute(query("outbox/take_chat"), {"thread": body.thread}).fetchall()
    return Messages(messages=[row["body"] for row in sorted(rows, key=lambda row: row["id"])])
