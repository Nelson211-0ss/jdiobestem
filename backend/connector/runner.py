"""
Running a tool: the dashboard's own API, called inside this process as the
person who connected.

There is no network hop and no password or token involved. The request is built
here, carries an `InProcessCall` saying who it is for, and goes to the same view
the dashboard's own request would reach. `auth.ConnectorAuthentication` turns
that into the signed-in user, and from there every check is the ordinary one.
"""

from __future__ import annotations

import io
import json
import logging
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.core.handlers.wsgi import WSGIRequest
from django.http import Http404
from django.urls import NoReverseMatch, Resolver404, resolve, reverse

from .models import ToolCall
from .tools import Tool

logger = logging.getLogger(__name__)

URLCONF = "config.urls"
USER_AGENT = "Jdiobe Claude connector"

#: An id is one plain word. Anything with a slash, a dot or a percent sign in
#: it could be read as a different address, so it is refused outright.
ID = re.compile(r"[A-Za-z0-9_-]{1,64}")

#: Values under a name like this never reach Claude and are never stored.
SECRET = re.compile(r"password|secret|token|api_?key|\bpin\b|otp", re.IGNORECASE)
REDACTED = "[hidden]"


@dataclass(frozen=True)
class InProcessCall:
    """Who a request made by this module is for, and why.

    It is an object on the request, which nothing arriving over the network can
    put there.
    """

    user: User
    record: ToolCall | None = None
    #: A person approved this one in the dashboard, and it runs as them.
    approved: bool = False


@dataclass(frozen=True)
class Answer:
    status: int
    data: Any  # what the API answered: JSON values, or text for a CSV

    @property
    def ok(self) -> bool:
        return self.status < 400

    @property
    def error(self) -> str:
        """The API's own words for what went wrong, in one line."""
        if self.ok:
            return ""
        if isinstance(self.data, dict) and self.data.get("detail"):
            return str(self.data["detail"])[:500]
        return json.dumps(self.data, default=str, ensure_ascii=False)[:500]


class BadArguments(ValueError):
    """The caller's mistake, in words worth showing them."""


def redact(value: Any) -> Any:
    """The same data with every secret blanked. Yes-or-no answers such as
    `has_password` say nothing secret, so only text is."""
    if isinstance(value, dict):
        return {
            k: REDACTED if isinstance(v, str) and v and SECRET.search(str(k)) else redact(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    return value


def path_for(tool: Tool, args: dict[str, Any]) -> str:
    """The address this tool runs, checked to be its own route and no other."""
    kwargs = {}
    for name, route_name in tool.params.items():
        value = str(args.get(name, ""))
        if not ID.fullmatch(value):
            raise BadArguments(f"{name} must be a plain id, such as 12.")
        kwargs[route_name] = value
    try:
        path = reverse(tool.view, urlconf=URLCONF, kwargs=kwargs)
        match = resolve(path, urlconf=URLCONF)
    except (NoReverseMatch, Resolver404):
        raise BadArguments("That id does not fit this record.") from None
    if match.view_name != tool.view or {k: str(v) for k, v in match.kwargs.items()} != kwargs:
        raise BadArguments("Those arguments would reach a different part of the dashboard.")
    return path


def _query(tool: Tool, args: dict[str, Any]) -> str:
    pairs = []
    for name, value in {**(args.get("query") or {}), **tool.fixed_query}.items():
        if value is None:
            continue
        pairs.append((name, str(value).lower() if isinstance(value, bool) else str(value)))
    return urlencode(pairs)


def run(outer, tool: Tool, args: dict[str, Any], call: InProcessCall) -> Answer:
    """Run one tool. `outer` is the request being answered, which lends the new
    one its host and address so that links and the log come out right."""
    path = path_for(tool, args)
    body = b""
    if tool.method != "GET":
        body = json.dumps({**(args.get("body") or {}), **tool.fixed_body}).encode()

    request = WSGIRequest({
        "REQUEST_METHOD": tool.method,
        "SCRIPT_NAME": "",
        "PATH_INFO": path,
        "QUERY_STRING": _query(tool, args),
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(body)),
        "SERVER_NAME": outer.META.get("SERVER_NAME", "localhost"),
        "SERVER_PORT": outer.META.get("SERVER_PORT", "443"),
        "SERVER_PROTOCOL": "HTTP/1.1",
        "HTTP_HOST": outer.get_host(),
        "HTTP_ACCEPT": "application/json",
        "HTTP_USER_AGENT": USER_AGENT,
        "HTTP_X_FORWARDED_FOR": outer.META.get("HTTP_X_FORWARDED_FOR", ""),
        "HTTP_X_FORWARDED_PROTO": outer.META.get("HTTP_X_FORWARDED_PROTO", ""),
        "REMOTE_ADDR": outer.META.get("REMOTE_ADDR", ""),
        "wsgi.input": io.BytesIO(body),
        "wsgi.errors": io.StringIO(),
        "wsgi.url_scheme": outer.scheme,
        "wsgi.version": (1, 0),
        "wsgi.multithread": False,
        "wsgi.multiprocess": True,
        "wsgi.run_once": False,
    })
    request.connector_call = call
    match = resolve(path, urlconf=URLCONF)
    request.resolver_match = match
    try:
        response = match.func(request, *match.args, **match.kwargs)
        if hasattr(response, "render") and not getattr(response, "is_rendered", True):
            response.render()
    except Http404:
        return Answer(404, {"detail": "Not found."})
    except (PermissionDenied, SuspiciousOperation):
        return Answer(403, {"detail": "Not permitted."})
    except Exception:
        # Outside this module Django would answer 500 and log it. Same here,
        # and the details stay in the server's log.
        logger.exception("Claude tool %s failed", tool.name)
        return Answer(500, {"detail": "The dashboard could not do that. Nothing more is known here."})

    content = b"".join(response) if response.streaming else response.content
    text = content.decode("utf-8", "replace")
    if "json" in response.headers.get("Content-Type", ""):
        try:
            return Answer(response.status_code, json.loads(text) if text else None)
        except ValueError:
            pass
    return Answer(response.status_code, text or None)
