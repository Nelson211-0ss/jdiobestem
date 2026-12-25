"""How the dashboard's API recognises a call this process made for Claude."""

from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import PermissionDenied

#: Never reached for Claude directly, whatever the tools say. The tools already
#: keep to this; it is checked again here so that a mistake in one of them
#: cannot change who may sign in or where a school's money goes.
#: (method, route name) pairs. "*" is every method that changes something.
NEEDS_A_PERSON = frozenset({
    ("*", "api:user-list"),
    ("*", "api:user-detail"),
    ("*", "api:staff-accounts"),
    ("*", "api:user-access-update"),
    ("*", "api:user-set-password"),
    ("*", "api:change-password"),
    ("*", "api:school-payment-detail-list"),
    ("*", "api:school-payment-detail-detail"),
})

SAFE = ("GET", "HEAD", "OPTIONS")


def needs_a_person(method: str, view_name: str, body) -> bool:
    if method in SAFE:
        return False
    if ("*", view_name) in NEEDS_A_PERSON:
        return True
    from .tools import ROUTING_FIELDS

    if not isinstance(body, dict):
        return False
    if view_name == "api:user-set-active":
        return bool(body.get("active"))  # restoring access, not taking it away
    return any(name in body for name in ROUTING_FIELDS)


class ConnectorAuthentication(BaseAuthentication):
    """
    Signs in the person a Claude call is for.

    The call is an object placed on the request by `runner.run`. Nothing that
    arrives over the network can carry one, so for every other request this
    does nothing and the usual ways in are tried.
    """

    def authenticate(self, request):
        from .runner import InProcessCall

        call = getattr(request._request, "connector_call", None)
        if not isinstance(call, InProcessCall):
            return None
        match = request._request.resolver_match
        if match.view_name.startswith("connector:"):
            raise PermissionDenied("Claude cannot manage its own connection.")
        if not call.approved and needs_a_person(request.method, match.view_name, request.data):
            raise PermissionDenied("This change needs a person to approve it in the dashboard.")
        return call.user, call
