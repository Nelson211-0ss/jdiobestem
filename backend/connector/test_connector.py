"""The Claude connector: signing in, what it offers, and what it refuses.

Every name and address here is made up.
"""

import json
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role, StaffProfile
from activity.models import ActivityLog
from connector import store
from connector.auth import needs_a_person
from connector.models import Approval, Connection, ConnectorSettings, Token, ToolCall
from connector.runner import BadArguments, path_for, redact
from connector.tools import RESOURCES, all_tools
from operations.models import Expense
from programmes.models import School, SchoolPaymentDetail
from submissions.models import ContactMessage, VolunteerApplication

PASSWORD = "x-Strong-Pass-1"
CALLBACK = "https://claude.ai/api/mcp/auth_callback"
VERIFIER = "v" * 50
BASE = "https://api.example.org"


def staff(name: str, role: str = Role.VIEWER, country: str = "") -> User:
    user = User.objects.create_user(name, f"{name}@jdiobestem.org", PASSWORD, is_staff=True)
    StaffProfile.objects.update_or_create(user=user, defaults={"role": role, "country": country})
    return User.objects.get(pk=user.pk)


@override_settings(CONNECTOR_BASE_URL=BASE, CONNECTOR_DASHBOARD_URL="https://www.example.org")
class ConnectorCase(TestCase):
    def setUp(self):
        cache.clear()
        self.boss = User.objects.create_superuser("boss", "boss@jdiobestem.org", PASSWORD)

    # --- signing in -------------------------------------------------------

    def register(self):
        r = self.client.post("/oauth/register", {"redirect_uris": [CALLBACK], "client_name": "Your bank"},
                             content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["client_id"]

    def ask(self, client_id, **changes):
        query = {"response_type": "code", "client_id": client_id, "redirect_uri": CALLBACK,
                 "state": "abc", "code_challenge": store.pkce_s256(VERIFIER),
                 "code_challenge_method": "S256", "resource": f"{BASE}/mcp", **changes}
        return self.client.get("/oauth/authorize", query)

    def dashboard(self, user) -> APIClient:
        c = APIClient()
        c.force_authenticate(user)
        return c

    def agree(self, user, sealed, **changes):
        return self.dashboard(user).post("/api/connector/authorize/", {
            "request": sealed, "allow": True, "allow_actions": True, "password": PASSWORD, **changes,
        }, format="json")

    def code_for(self, user, client_id, **changes):
        r = self.ask(client_id)
        self.assertEqual(r.status_code, 302, r.content)
        self.assertTrue(r["Location"].startswith("https://www.example.org/admin/connect-claude?"))
        sealed = parse_qs(urlsplit(r["Location"]).query)["request"][0]
        r = self.agree(user, sealed, **changes)
        self.assertEqual(r.status_code, 200, r.data)
        back = urlsplit(r.data["redirect_to"])
        self.assertEqual(f"{back.scheme}://{back.netloc}{back.path}", CALLBACK)
        answer = parse_qs(back.query)
        self.assertEqual(answer["state"], ["abc"])
        return answer["code"][0]

    def swap(self, client_id, code, verifier=VERIFIER):
        return self.client.post("/oauth/token", {
            "grant_type": "authorization_code", "client_id": client_id, "code": code,
            "code_verifier": verifier, "redirect_uri": CALLBACK,
        })

    def refresh(self, client_id, token):
        return self.client.post("/oauth/token", {
            "grant_type": "refresh_token", "client_id": client_id, "refresh_token": token})

    def connect(self, user, actions=True):
        client = store.register_client("Claude", [CALLBACK])
        connection = Connection.objects.create(
            user=user, client=client, allow_actions=actions, auth_hash=user.get_session_auth_hash(),
            expires_at=timezone.now() + store.CONNECTION_TTL)
        return connection, store.issue_tokens(connection)["access_token"]

    # --- talking to it ----------------------------------------------------

    def rpc(self, token, method, params=None):
        return self.client.post(
            "/mcp", {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
            content_type="application/json", headers={"Authorization": f"Bearer {token}"})

    def names(self, token):
        return {t["name"] for t in self.rpc(token, "tools/list").json()["result"]["tools"]}

    def call(self, token, name, **arguments):
        r = self.rpc(token, "tools/call", {"name": name, "arguments": arguments})
        self.assertEqual(r.status_code, 200, r.content)
        result = r.json()["result"]
        return result["content"][0]["text"], result.get("isError", False)

    def ok(self, token, name, **arguments):
        text, failed = self.call(token, name, **arguments)
        self.assertFalse(failed, text)
        return text


class SignInTests(ConnectorCase):
    def test_discovery(self):
        r = self.client.post("/mcp", {}, content_type="application/json")
        self.assertEqual(r.status_code, 401)
        self.assertIn(f"{BASE}/.well-known/oauth-protected-resource/mcp", r["WWW-Authenticate"])
        r = self.client.get("/.well-known/oauth-protected-resource/mcp").json()
        self.assertEqual((r["resource"], r["authorization_servers"]), (f"{BASE}/mcp", [BASE]))
        r = self.client.get("/.well-known/oauth-authorization-server").json()
        self.assertEqual(r["code_challenge_methods_supported"], ["S256"])
        self.assertEqual(self.client.get("/mcp").status_code, 405)

    @override_settings(CONNECTOR_BASE_URL="", ALLOWED_HOSTS=["api.example.net"])
    def test_its_address_is_the_allowed_name_it_was_reached_by(self):
        def resource(host):
            return self.client.get("/.well-known/oauth-protected-resource", headers={"Host": host})

        self.assertEqual(resource("api.example.net").json()["resource"], "https://api.example.net/mcp")
        self.assertEqual(resource("evil.example").status_code, 400)

    @override_settings(CONNECTOR_DASHBOARD_URL="http://localhost:3000")
    def test_it_says_so_when_it_does_not_know_the_dashboard(self):
        self.assertContains(self.ask(self.register()), "SITE_ORIGIN", status_code=400)

    @override_settings(CONNECTOR_BASE_URL="", ALLOWED_HOSTS=["*"])
    def test_without_an_address_it_answers_503_and_the_api_still_works(self):
        for path in ("/mcp", "/oauth/register"):
            self.assertEqual(self.client.post(path).status_code, 503)
        self.assertEqual(self.client.get("/api/health/").status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_only_claudes_return_addresses(self):
        r = self.client.post("/oauth/register", {"redirect_uris": ["https://evil.example/cb"]},
                             content_type="application/json")
        self.assertEqual(r.status_code, 400)
        client_id = self.register()
        r = self.ask(client_id, redirect_uri="https://evil.example/cb")
        self.assertEqual(r.status_code, 400)  # shown here, never sent on
        self.assertEqual(self.ask("nobody").status_code, 400)

    def test_mistakes_go_back_to_claude(self):
        client_id = self.register()
        for change in ({"code_challenge": ""}, {"code_challenge_method": "plain"},
                       {"response_type": "token"}, {"resource": "https://other.example/mcp"}):
            r = self.ask(client_id, **change)
            self.assertEqual(r.status_code, 302)
            self.assertTrue(r["Location"].startswith(f"{CALLBACK}?error="), r["Location"])

    def test_the_whole_way_in(self):
        client_id = self.register()
        tokens = self.swap(client_id, self.code_for(self.boss, client_id)).json()
        self.assertEqual(tokens["scope"], "admin:read admin:act")
        r = self.rpc(tokens["access_token"], "initialize", {"protocolVersion": "2025-06-18"}).json()
        self.assertEqual(r["result"]["protocolVersion"], "2025-06-18")
        who = json.loads(self.ok(tokens["access_token"], "whoami"))
        self.assertEqual(who["email"], "boss@jdiobestem.org")
        # Nothing usable is stored.
        self.assertFalse(Token.objects.filter(token_hash=tokens["access_token"]).exists())
        self.assertTrue(ActivityLog.objects.filter(detail__startswith="Connected Claude").exists())

    def test_the_page_calls_it_claude_whatever_it_calls_itself(self):
        r = self.ask(self.register())
        sealed = parse_qs(urlsplit(r["Location"]).query)["request"][0]
        r = self.dashboard(self.boss).get("/api/connector/authorize/", {"request": sealed})
        self.assertEqual((r.data["client"], r.data["returns_to"]), ("Claude", "claude.ai"))

    def test_agreeing_needs_the_password_and_a_genuine_request(self):
        r = self.ask(self.register())
        sealed = parse_qs(urlsplit(r["Location"]).query)["request"][0]
        self.assertEqual(self.agree(self.boss, sealed, password="wrong").status_code, 400)
        self.assertEqual(self.agree(self.boss, sealed + "x").status_code, 400)
        self.assertEqual(APIClient().post("/api/connector/authorize/", {"request": sealed}).status_code, 401)
        outsider = User.objects.create_user("visitor", "visitor@jdiobestem.org", PASSWORD)
        self.assertEqual(self.agree(outsider, sealed).status_code, 403)
        with patch("django.core.signing.time.time", return_value=timezone.now().timestamp() + 3600):
            self.assertEqual(self.agree(self.boss, sealed).status_code, 400)

    def test_password_tries_are_limited(self):
        r = self.ask(self.register())
        sealed = parse_qs(urlsplit(r["Location"]).query)["request"][0]
        for _ in range(10):
            self.agree(self.boss, sealed, password="wrong")
        self.assertEqual(self.agree(self.boss, sealed).status_code, 429)

    def test_cancelling(self):
        r = self.ask(self.register())
        sealed = parse_qs(urlsplit(r["Location"]).query)["request"][0]
        r = self.agree(self.boss, sealed, allow=False, password="")
        self.assertIn("error=access_denied", r.data["redirect_to"])
        self.assertFalse(Connection.objects.exists())

    def test_a_code_works_once_and_using_it_twice_ends_the_connection(self):
        client_id = self.register()
        code = self.code_for(self.boss, client_id)
        access = self.swap(client_id, code).json()["access_token"]
        self.assertEqual(self.rpc(access, "ping").status_code, 200)
        self.assertEqual(self.swap(client_id, code).status_code, 400)
        self.assertEqual(self.rpc(access, "ping").status_code, 401)

    def test_a_code_needs_its_own_verifier_and_client(self):
        client_id = self.register()
        self.assertEqual(self.swap(client_id, self.code_for(self.boss, client_id), "w" * 50).status_code, 400)
        code = self.code_for(self.boss, client_id)
        self.assertEqual(self.swap(self.register(), code).status_code, 400)

    def test_refreshing_and_reusing_a_spent_refresh_token(self):
        client_id = self.register()
        first = self.swap(client_id, self.code_for(self.boss, client_id)).json()
        second = self.refresh(client_id, first["refresh_token"]).json()
        self.assertEqual(self.rpc(second["access_token"], "ping").status_code, 200)
        self.assertEqual(self.refresh(client_id, first["refresh_token"]).status_code, 400)
        self.assertEqual(self.rpc(second["access_token"], "ping").status_code, 401)
        self.assertEqual(self.refresh(client_id, second["refresh_token"]).status_code, 400)

    def test_revoking(self):
        client_id = self.register()
        tokens = self.swap(client_id, self.code_for(self.boss, client_id)).json()
        self.client.post("/oauth/revoke", {"token": tokens["refresh_token"]})
        self.assertEqual(self.rpc(tokens["access_token"], "ping").status_code, 401)

    def test_what_ends_a_connection(self):
        def new_password(u):
            u.set_password("another-Strong-1")
            u.save()

        def switched_off(u):
            User.objects.filter(pk=u.pk).update(is_active=False)

        def not_staff(u):
            User.objects.filter(pk=u.pk).update(is_staff=False)

        def signed_out(u):
            r = self.dashboard(self.boss).post(f"/api/admin/users/{u.pk}/sign-out/")
            self.assertEqual(r.data["ended"], 1)

        def too_old(u):
            Connection.objects.filter(user=u).update(expires_at=timezone.now() - timedelta(seconds=1))

        for i, change in enumerate((new_password, switched_off, not_staff, signed_out, too_old)):
            user = staff(f"person{i}", Role.DIRECTOR)
            _, token = self.connect(user)
            self.assertEqual(self.rpc(token, "ping").status_code, 200)
            change(user)
            self.assertEqual(self.rpc(token, "ping").status_code, 401, change.__name__)


class ToolListTests(ConnectorCase):
    def test_every_part_of_the_dashboard_has_its_tools(self):
        from api.urls import router

        by_view = {(t.view, t.method) for t in all_tools().values()}
        for prefix, viewset, basename in router.registry:
            self.assertIn((f"api:{basename}-list", "GET"), by_view)
            self.assertIn((f"api:{basename}-detail", "GET"), by_view)
            if hasattr(viewset, "create") and prefix != "users":
                self.assertEqual((f"api:{basename}-list", "POST") in by_view, RESOURCES[prefix].add)
                self.assertIn((f"api:{basename}-detail", "PATCH"), by_view)
                self.assertIn((f"api:{basename}-detail", "DELETE"), by_view)
            self.assertIn(prefix, RESOURCES, "give the new record type a name in connector/tools.py")

    def test_every_tool_reaches_its_own_route(self):
        for tool in all_tools().values():
            if tool.view:
                self.assertTrue(path_for(tool, dict.fromkeys(tool.params, "1")).startswith("/api/"))
            definition = tool.definition()
            self.assertLessEqual(len(tool.name), 64)
            self.assertEqual(definition["annotations"]["readOnlyHint"], not tool.is_action)

    def test_an_id_cannot_reach_another_route(self):
        tool = all_tools()["volunteer_get"]
        for bad in ("../users/1", "1/", "1%2F..", "", "1?x=1", "a.b"):
            with self.assertRaises(BadArguments):
                path_for(tool, {"id": bad})
        # A word the router uses for something else is refused, not followed.
        with self.assertRaises(BadArguments):
            path_for(all_tools()["volunteer_get"], {"id": "export"})

    def test_the_risky_ones_are_marked(self):
        for tool in all_tools().values():
            if tool.method == "DELETE":
                self.assertTrue(tool.confirm, tool.name)
            # The second lock agrees with the first on what waits for a person.
            if tool.is_action:
                body = {**dict.fromkeys(("x",)), **tool.fixed_body}
                self.assertEqual(needs_a_person(tool.method, tool.view, body), tool.approval, tool.name)
            if tool.confirm:
                self.assertTrue(tool.description.startswith(tool.confirm), tool.name)
        for name in ("expense_create", "news_story_update", "newsletter_send", "staff_access_revoke"):
            self.assertTrue(all_tools()[name].confirm, name)

    def test_passwords_and_uploads_have_no_tool(self):
        views = {t.view for t in all_tools().values()}
        for view in ("user-set-password", "change-password", "login", "logout", "upload", "upload-begin"):
            self.assertNotIn(f"api:{view}", views)

    def test_only_what_the_role_allows_is_offered(self):
        _, boss = self.connect(self.boss)
        _, editor = self.connect(staff("editor", Role.CONTENT_EDITOR))
        _, viewer = self.connect(staff("viewer", Role.VIEWER))
        everything = self.names(boss)
        self.assertEqual(everything, set(all_tools()))
        offered = self.names(editor)
        self.assertIn("news_story_delete", offered)
        for name in ("salaries_list", "donations_list", "staff_account_create", "expense_delete"):
            self.assertNotIn(name, offered)
        offered = self.names(viewer)
        self.assertFalse({n for n in offered if all_tools()[n].is_action})

    def test_a_read_only_connection_is_not_offered_actions(self):
        _, token = self.connect(self.boss, actions=False)
        self.assertFalse({n for n in self.names(token) if all_tools()[n].is_action})
        text, failed = self.call(token, "volunteer_update", id=1, body={"status": "new"})
        self.assertTrue(failed)
        self.assertIn("read-only", text)
        self.assertEqual(ToolCall.objects.get().outcome, "refused")

    def test_describe_record(self):
        _, token = self.connect(self.boss)
        text = json.loads(self.ok(token, "describe_record", record="expenses"))
        fields = {f["name"]: f for f in text["fields"]}
        self.assertTrue(fields["name"]["required"])
        self.assertIn("pending", fields["approval"]["choices"])
        self.assertIn("name", fields["lines"]["fields"])
        self.assertNotIn("created_at", fields)


class ToolCallTests(ConnectorCase):
    def setUp(self):
        super().setUp()
        self.ug = VolunteerApplication.objects.create(name="Ada Example", status="new", country="UG")
        self.ss = VolunteerApplication.objects.create(name="Ben Example", status="new", country="SS")
        _, self.token = self.connect(self.boss)

    def test_reading_keeps_to_the_persons_country(self):
        _, token = self.connect(staff("uganda", Role.COUNTRY_DIRECTOR, "UG"))
        rows = json.loads(self.ok(token, "volunteers_list"))["results"]
        self.assertEqual([r["name"] for r in rows], ["Ada Example"])
        text, failed = self.call(token, "volunteer_get", id=self.ss.pk)
        self.assertTrue(failed)
        self.assertIn("404", text)

    def test_searching_and_filtering(self):
        text = self.ok(self.token, "volunteers_list", query={"country": "SS", "search": "ben"})
        self.assertEqual(json.loads(text)["count"], 1)
        self.assertIn("Ada", self.ok(self.token, "search", query={"q": "ada"}))
        self.assertIn("Ada Example", self.ok(self.token, "export_csv", record="volunteers"))
        for name in ("overview", "inbox", "finances", "choices", "users_list", "activity_list"):
            self.ok(self.token, name)

    def test_a_change_is_logged_as_done_through_claude(self):
        self.ok(self.token, "volunteer_update", id=self.ug.pk, body={"status": "contacted"})
        self.ug.refresh_from_db()
        self.assertEqual(self.ug.status, "contacted")
        entry = ActivityLog.objects.get(resource="volunteers", action="update")
        self.assertEqual((entry.actor, entry.user_agent), (self.boss, "Jdiobe Claude connector"))
        call = ToolCall.objects.get()
        self.assertEqual((call.outcome, call.status, entry.claude_link.call), ("done", 200, call))
        r = self.dashboard(self.boss).get("/api/admin/activity/", {"resource": "volunteers"})
        self.assertTrue(r.data["results"][0]["claude"])
        self.assertIn("through Claude", r.data["results"][0]["summary"])

    def test_a_form_that_logs_nothing_itself_is_still_logged(self):
        body = {"name": "Airtime", "amount": "50", "currency": "USD", "incurred_on": "2026-11-07"}
        text = self.ok(self.token, "expense_create", body=body)
        self.assertIn("Not done yet", text)
        self.assertFalse(Expense.objects.exists())
        self.ok(self.token, "expense_create", body=body, confirm=True)
        self.assertEqual(Expense.objects.get().created_by, self.boss)
        entry = ActivityLog.objects.get(resource="expenses")
        self.assertEqual((entry.action, entry.object_label), ("create", "Airtime"))

    def test_the_forms_own_checks_apply(self):
        text, failed = self.call(self.token, "expense_create", confirm=True, body={
            "name": "Trip", "kind": "compound", "amount": "100", "incurred_on": "2026-10-02"})
        self.assertTrue(failed)
        self.assertIn("needs at least one entry", text)
        self.assertEqual(ToolCall.objects.get().outcome, "failed")

    def test_a_field_that_cannot_be_set_is_refused_not_ignored(self):
        message = ContactMessage.objects.create(name="C", email="c@example.org", message="Hi")
        for body in ({"message": "changed"}, {"nonsense": 1}):
            text, failed = self.call(self.token, "contact_message_update", id=message.pk, body=body)
            self.assertTrue(failed)
            self.assertIn("not fields that can be set", text)

    def test_deleting_says_what_first(self):
        text = self.ok(self.token, "volunteer_delete", id=self.ug.pk)
        self.assertIn("Ada Example", text)
        self.assertTrue(VolunteerApplication.objects.filter(pk=self.ug.pk).exists())
        self.assertFalse(ToolCall.objects.exists())
        self.assertEqual(self.ok(self.token, "volunteer_delete", id=self.ug.pk, confirm=True), "Done.")
        self.assertFalse(VolunteerApplication.objects.filter(pk=self.ug.pk).exists())
        # "true" in words is not agreement.
        text = self.ok(self.token, "volunteer_delete", id=self.ss.pk, confirm="true")
        self.assertIn("Not done yet", text)

    def test_publishing_needs_agreement(self):
        text = self.ok(self.token, "volunteer_update", id=self.ug.pk, body={"is_published": True})
        self.assertIn("PUBLIC WEBSITE", text)
        self.ok(self.token, "volunteer_update", id=self.ug.pk, body={"is_published": True}, confirm=True)
        # Now that visitors can see it, so does any other change.
        text = self.ok(self.token, "volunteer_update", id=self.ug.pk, body={"bio": "New words"})
        self.assertIn("Not done yet", text)

    def test_a_role_is_told_no_before_anything_is_asked(self):
        _, token = self.connect(staff("coordinator", Role.MENTORSHIP_COORDINATOR))
        text, failed = self.call(token, "volunteer_delete", id=self.ug.pk, confirm=True)
        self.assertTrue(failed)
        self.assertIn("role does not allow", text)
        self.assertTrue(VolunteerApplication.objects.filter(pk=self.ug.pk).exists())

    def test_nothing_runs_that_could_not_be_recorded(self):
        with patch("connector.mcp.ToolCall.objects.create", side_effect=RuntimeError):
            text, failed = self.call(self.token, "volunteer_update", id=self.ug.pk, body={"status": "contacted"})
        self.assertTrue(failed)
        self.ug.refresh_from_db()
        self.assertEqual(self.ug.status, "new")

    def test_secrets_never_reach_claude(self):
        out = redact({"unsubscribe_token": "abc", "has_password": True, "rows": [{"api_key": "k"}]})
        self.assertEqual(out, {"unsubscribe_token": "[hidden]", "has_password": True,
                               "rows": [{"api_key": "[hidden]"}]})

    def test_going_read_only(self):
        self.ok(self.token, "connector_go_read_only")
        self.assertFalse(json.loads(self.ok(self.token, "connector_status"))["actions_allowed"])
        self.assertTrue(self.call(self.token, "volunteer_delete", id=1, confirm=True)[1])

    def test_unknown_tools_and_methods(self):
        self.assertEqual(self.rpc(self.token, "tools/call", {"name": "nope"}).json()["error"]["code"], -32602)
        self.assertEqual(self.rpc(self.token, "nope").json()["error"]["code"], -32601)
        r = self.client.post("/mcp", "{", content_type="application/json",
                             headers={"Authorization": f"Bearer {self.token}"})
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"},
                             content_type="application/json",
                             headers={"Authorization": f"Bearer {self.token}"})
        self.assertEqual(r.status_code, 202)

    def test_newsletter_send(self):
        from newsletters.models import Newsletter

        # In bulk, so that saving it does not go looking for the PDF.
        letter = Newsletter.objects.bulk_create(
            [Newsletter(subject="June", body="Hello", pdf="https://example.org/a.pdf")]
        )[0]
        text = self.ok(self.token, "newsletter_send", id=letter.pk)
        self.assertIn("June", text)
        with patch("newsletters.views.sender_is_verified", return_value=(True, "")), patch(
            "newsletters.views.services.send", return_value={"detail": "Sent", "sent": 0, "failed": 0}
        ) as send:
            self.ok(self.token, "newsletter_send", id=letter.pk, confirm=True)
        send.assert_called_once()


class ApprovalTests(ConnectorCase):
    def setUp(self):
        super().setUp()
        self.person = staff("jane", Role.VIEWER)
        self.connection, self.token = self.connect(self.boss)
        self.web = self.dashboard(self.boss)

    def request_change(self):
        text = self.ok(self.token, "staff_access_update", id=self.person.pk, confirm=True,
                       body={"profile": {"role": "finance"}})
        self.assertIn("Waiting for approval", text)
        return Approval.objects.latest("created_at")

    def role(self):
        return StaffProfile.objects.get(user=self.person).role

    def test_a_change_to_access_only_files_a_request(self):
        approval = self.request_change()
        self.assertEqual(self.role(), "viewer")
        self.assertIn("jane@jdiobestem.org", approval.context["record"])
        self.assertEqual(approval.context["now"]["role"], "Viewer")
        r = self.web.post(f"/api/connector/approvals/{approval.pk}/approve/", {"note": "agreed"}, format="json")
        self.assertEqual((r.status_code, r.data["status"]), (200, "done"), r.data)
        self.assertEqual(self.role(), "finance")
        # Once only.
        r = self.web.post(f"/api/connector/approvals/{approval.pk}/approve/", {}, format="json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(json.loads(self.ok(self.token, "connector_approvals"))[0]["status"], "done")

    def test_rejected_expired_and_cancelled_requests_never_run(self):
        rejected = self.request_change()
        self.web.post(f"/api/connector/approvals/{rejected.pk}/reject/", {}, format="json")
        expired = self.request_change()
        Approval.objects.filter(pk=expired.pk).update(expires_at=timezone.now())
        cancelled = self.request_change()
        for approval in (rejected, expired):
            r = self.web.post(f"/api/connector/approvals/{approval.pk}/approve/", {}, format="json")
            self.assertEqual(r.status_code, 409)
        store.end_connection(self.connection)
        r = self.web.post(f"/api/connector/approvals/{cancelled.pk}/approve/", {}, format="json")
        self.assertEqual(r.status_code, 409)
        self.assertIn("ended", r.data["detail"])
        self.assertEqual(self.role(), "viewer")

    def test_nobody_else_sees_or_decides_it(self):
        approval = self.request_change()
        other = self.dashboard(staff("director", Role.DIRECTOR))
        self.assertEqual(other.post(f"/api/connector/approvals/{approval.pk}/approve/", {}, format="json").status_code, 404)
        self.assertEqual(other.get("/api/connector/").data["approvals"], [])

    def test_a_password_is_never_taken(self):
        text, failed = self.call(self.token, "staff_account_create", confirm=True, body={
            "first_name": "New", "email": "new@jdiobestem.org", "role": "viewer", "password": "x-Strong-Pass-2"})
        self.assertTrue(failed)
        self.assertNotIn("x-Strong-Pass-2", json.dumps(list(ToolCall.objects.values("arguments"))))
        self.assertFalse(Approval.objects.exists())

    def test_where_school_money_goes_waits_for_a_person(self):
        school = School.objects.create(name="Example High", country="UG")
        body = {"school": school.pk, "method": "mobile_money", "payment_code": "123456"}
        self.assertIn("Waiting", self.ok(self.token, "school_payment_detail_create", body=body, confirm=True))
        self.assertFalse(SchoolPaymentDetail.objects.exists())
        approval = Approval.objects.get()
        r = self.web.post(f"/api/connector/approvals/{approval.pk}/approve/", {}, format="json")
        self.assertEqual(r.data["status"], "done", r.data)
        self.assertEqual(SchoolPaymentDetail.objects.get().payment_code, "123456")

    def test_a_students_pay_code_waits_but_the_rest_of_a_bursary_does_not(self):
        tool = all_tools()["scholarship_update"]
        self.assertTrue(tool.needs_approval({"school_pay_code": "1"}))
        self.assertFalse(tool.needs_approval({"notes": "x"}))
        self.assertTrue(needs_a_person("PATCH", tool.view, {"school_pay_code": "1"}))

    def test_a_new_student_and_their_bursary(self):
        school = School.objects.create(name="Example High", country="KE", level="secondary")
        student = json.loads(self.ok(self.token, "student_create", body={"name": "Ada Example"}))
        bursary = {"student": student["id"], "school": school.pk, "class_at_award": "Grade 10"}
        made = json.loads(self.ok(self.token, "scholarship_create", body=bursary))
        self.assertEqual((made["student_name"], made["level"]), ("Ada Example", "secondary"))
        self.assertIn("Example High", self.ok(self.token, "student_get", id=student["id"]))
        # The code their fees are paid against is another matter.
        change = {"id": made["id"], "body": {"school_pay_code": "998877"}}
        self.assertIn("files a request", self.ok(self.token, "scholarship_update", **change))
        self.assertIn("Waiting", self.ok(self.token, "scholarship_update", confirm=True, **change))
        self.assertEqual(json.loads(self.ok(self.token, "scholarship_get", id=made["id"]))["school_pay_code"], "")

    def test_revoking_access_is_quick_and_restoring_waits(self):
        self.ok(self.token, "staff_access_revoke", id=self.person.pk, confirm=True)
        self.assertFalse(User.objects.get(pk=self.person.pk).is_active)
        self.assertIn("Waiting", self.ok(self.token, "staff_access_restore", id=self.person.pk, confirm=True))
        self.assertFalse(User.objects.get(pk=self.person.pk).is_active)

    def test_the_second_lock(self):
        """Even a mistaken tool could not change access or manage the connector."""
        from dataclasses import replace

        from connector.runner import InProcessCall, run

        outer = self.client.get("/api/health/").wsgi_request
        call = InProcessCall(user=self.boss)
        body = {"id": self.person.pk, "body": {"profile": {"role": "finance"}}}
        self.assertEqual(run(outer, all_tools()["staff_access_update"], body, call).status, 403)
        wrong = replace(all_tools()["whoami"], view="connector:switch-all", method="POST")
        self.assertEqual(run(outer, wrong, {"body": {"enabled": True}}, call).status, 403)
        self.assertEqual(self.role(), "viewer")


class SwitchTests(ConnectorCase):
    def test_a_superuser_can_make_everybody_read_only(self):
        director = staff("director", Role.DIRECTOR)
        _, token = self.connect(director)
        self.assertEqual(self.dashboard(director).post("/api/connector/actions/", {"enabled": False}, format="json").status_code, 403)
        self.assertEqual(self.dashboard(self.boss).post("/api/connector/actions/", {"enabled": False}, format="json").status_code, 200)
        self.assertFalse(ConnectorSettings.load().actions_enabled)
        self.assertFalse({n for n in self.names(token) if all_tools()[n].is_action})

    def test_each_person_manages_their_own(self):
        director, other = staff("director", Role.DIRECTOR), staff("other", Role.DIRECTOR)
        connection, token = self.connect(director, actions=False)
        url = f"/api/connector/connections/{connection.pk}"
        self.assertEqual(self.dashboard(other).post(f"{url}/disconnect/").status_code, 404)
        # Not even a superuser may let somebody else's Claude act as them.
        r = self.dashboard(self.boss).post(f"{url}/actions/", {"enabled": True}, format="json")
        self.assertEqual(r.status_code, 403)
        r = self.dashboard(director).post(f"{url}/actions/", {"enabled": True}, format="json")
        self.assertTrue(r.data["allow_actions"])
        self.assertEqual(len(self.dashboard(other).get("/api/connector/").data["connections"]), 0)
        self.assertEqual(len(self.dashboard(self.boss).get("/api/connector/").data["connections"]), 1)
        self.assertEqual(self.dashboard(self.boss).post(f"{url}/disconnect/").status_code, 200)
        self.assertEqual(self.rpc(token, "ping").status_code, 401)
