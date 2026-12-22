"""Users and companies: /v1/admin."""

from fastapi import APIRouter

from app.travelagent.stubs import ServiceIndex, add_stub

# TODO: require ADMIN_TOKEN before any of these does real work.
router = APIRouter(prefix="/v1/admin", tags=["admin"])


@router.get("")
def admin_index() -> ServiceIndex:
    return ServiceIndex(service="admin")


add_stub(router, "GET", "/users/{id}", "One user")
add_stub(router, "PATCH", "/users/{id}", "Change a user's level, manager or location")
add_stub(router, "PUT", "/companies/{id}/seniority-levels", "Replace the seniority table")
