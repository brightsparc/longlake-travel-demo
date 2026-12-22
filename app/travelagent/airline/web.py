"""Mock airline website, for the browser MCP: /airline/web. Not versioned: it is a web page."""

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from app.travelagent.stubs import add_stub

router = APIRouter(prefix="/airline/web", tags=["airline website"])


@router.get("", response_class=HTMLResponse)
def airline_web_index() -> str:
    return "<!doctype html><title>Mock airline</title><h1>Mock airline</h1>"


add_stub(router, "GET", "/search", "Search results page")
