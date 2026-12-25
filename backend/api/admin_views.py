"""
Dashboard API: authentication, statistics, and CRUD over every model.

One ViewSet per model, each declaring what may be searched, filtered and
ordered. The Next.js dashboard is generic — it renders whatever a resource
declares — so this file is where a screen's behaviour is actually decided.
"""

from django.contrib.auth import authenticate
import django_filters
from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from activity.models import ActivityLog
from activity.recorder import LoggedViewSetMixin, record
from rest_framework import status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from content_cms.models import (
    MagazineIssue,
    NewsStory,
    PageBlock,
    Programme,
    SiteStat,
    TeamMember,
)
from donations.models import Donation
from programmes.models import (
    Cohort,
    Mentee,
    Mentor,
    MentorshipPairing,
    ProjectAward,
    School,
    SchoolPaymentDetail,
    ScienceFairProject,
)
from submissions.models import (
    ContactMessage,
    NewsletterSubscriber,
    ProjectProposal,
    VolunteerApplication,
)

from . import admin_serializers as s
from accounts import policy

from .permissions import IsStaff, ResourcePermission
from core.countries import Country
from core.exporting import ExportableMixin


# ---------------------------------------------------------------- auth


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    """
    Exchange staff credentials for an API token.

    Sign-in is by work email, and only at the Foundation's own domain. That ties
    every account to a mailbox the Foundation controls, so removing somebody's
    mailbox removes their way in — where a username outlives the person.

    The dashboard stores the token in an httpOnly cookie, so it is never
    readable from JavaScript. Non-staff accounts are refused here rather than
    later: an authenticated non-staff token would otherwise be a valid
    credential with nothing to use it on.
    """
    # `username` is still read so a client mid-deploy is not broken by the
    # rename; both carry an email address now.
    identifier = str(request.data.get("email") or request.data.get("username") or "").strip()
    password = str(request.data.get("password", ""))

    if not identifier or not password:
        return Response(
            {"detail": "Enter your work email and password."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    domain = settings.STAFF_EMAIL_DOMAIN
    if not identifier.lower().endswith(f"@{domain}"):
        # Saying so plainly gives nothing away — it is a rule about addresses,
        # not a statement about which accounts exist.
        record(
            request,
            action=ActivityLog.Action.LOGIN_FAILED,
            detail=f"Sign-in refused, not a {domain} address: '{identifier[:60]}'",
        )
        return Response(
            {"detail": f"Sign in with your @{domain} email address."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # One address, one account. Two accounts sharing an address would make the
    # credential ambiguous, so it is refused rather than resolved by guessing.
    matches = list(User.objects.filter(email__iexact=identifier)[:2])
    user = None
    if len(matches) == 1:
        user = authenticate(request, username=matches[0].username, password=password)
    if user is None or not user.is_active:
        # The address is recorded but never the password, and the response is
        # identical whether the address is unknown, the password is wrong or
        # the account is inactive — so this cannot be used to discover which
        # accounts exist.
        record(
            request,
            action=ActivityLog.Action.LOGIN_FAILED,
            detail=f"Failed sign-in for '{identifier[:60]}'",
        )
        return Response(
            {"detail": "Those details were not recognised."}, status=status.HTTP_401_UNAUTHORIZED
        )
    if not user.is_staff:
        record(
            request,
            actor=user,
            action=ActivityLog.Action.LOGIN_FAILED,
            detail="Signed in with an account that has no dashboard access",
        )
        return Response(
            {"detail": "This account does not have dashboard access."},
            status=status.HTTP_403_FORBIDDEN,
        )

    token, _ = Token.objects.get_or_create(user=user)
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])

    record(request, actor=user, action=ActivityLog.Action.LOGIN, detail="Signed in")

    return Response({"token": token.key, "user": _identity(user)})


@api_view(["POST"])
@permission_classes([IsStaff])
def logout(request):
    """Destroy the token, so signing out invalidates it everywhere."""
    record(request, action=ActivityLog.Action.LOGOUT, detail="Signed out")
    Token.objects.filter(user=request.user).delete()
    return Response({"ok": True})



@api_view(["POST"])
@permission_classes([IsStaff])
def change_password(request):
    """
    Change your own password. Nobody else's — that is a separate, deliberate act
    by an administrator, not something this endpoint quietly allows.

    The current password is required even though the caller is already
    authenticated: a token left behind on a shared machine should not be enough
    to take an account over.
    """
    current = str(request.data.get("current_password", ""))
    new = str(request.data.get("new_password", ""))
    confirm = str(request.data.get("confirm_password", ""))

    if not current or not new:
        return Response(
            {"detail": "Enter your current password and a new one."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not request.user.check_password(current):
        record(
            request,
            action=ActivityLog.Action.LOGIN_FAILED,
            detail="Failed password change: current password was wrong",
        )
        return Response(
            {"current_password": ["That is not your current password."]},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if confirm and new != confirm:
        return Response(
            {"confirm_password": ["The two new passwords do not match."]},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if new == current:
        return Response(
            {"new_password": ["Your new password must be different from the current one."]},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        validate_password(new, user=request.user)
    except DjangoValidationError as exc:
        return Response({"new_password": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

    request.user.set_password(new)
    request.user.save(update_fields=["password"])

    # Changing a password should end every other session. The token is reissued
    # so the person doing it stays signed in here, and anyone holding the old
    # one is turned out.
    Token.objects.filter(user=request.user).delete()
    token, _created = Token.objects.get_or_create(user=request.user)

    record(
        request,
        action=ActivityLog.Action.ACCESS_CHANGE,
        resource="users",
        object_id=str(request.user.pk),
        object_label=request.user.get_full_name() or request.user.username,
        detail="Changed their own password",
    )

    return Response(
        {
            "detail": "Password changed. Any other signed-in sessions have been ended.",
            "token": token.key,
        }
    )

def _identity(user):
    """Who someone is, plus everything the dashboard needs to render for them.

    `permissions` is for the interface — it decides which nav items and buttons
    to draw. The API re-checks every request regardless; a hidden button is a
    convenience, never a control.
    """
    profile = policy.profile_of(user)
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "name": user.get_full_name() or user.username,
        "is_superuser": user.is_superuser,
        "role": policy.role_of(user),
        "role_display": (
            "Super administrator" if user.is_superuser
            else (profile.get_role_display() if profile else "Viewer")
        ),
        "country": policy.country_of(user),
        "country_label": profile.country_label if profile else "All countries",
        # Comes from the team page rather than being uploaded twice, so a
        # person's photograph is maintained in one place.
        "avatar": profile.profile_photo if profile else "",
        "position": profile.position if profile else "",
        "department": profile.department if profile else "",
        "permissions": policy.permissions_for(user),
    }


@api_view(["GET"])
@permission_classes([IsStaff])
def me(request):
    return Response(_identity(request.user))


# ---------------------------------------------------------------- overview


#: Where the Foundation works. GLOBAL is about records, not a place on the map.
COUNTRIES = tuple((code, label) for code, label in Country.choices if code != Country.GLOBAL)


def _inbox(user):
    """What is waiting: new submissions per queue, through the same scope."""

    def waiting(model, resource):
        if not policy.can(user, resource, "view"):
            return 0
        return policy.scope(user, model.objects.all(), resource).filter(status="new").count()

    counts = {
        "volunteers": waiting(VolunteerApplication, "volunteers"),
        "contact": waiting(ContactMessage, "contact-messages"),
        "proposals": waiting(ProjectProposal, "proposals"),
    }
    counts["total"] = sum(counts.values())
    return counts


@api_view(["GET"])
@permission_classes([IsStaff])
def inbox(request):
    """Just the waiting counts, for the bell in the header of every page.

    Kept apart from `stats` so drawing the header does not run the whole
    overview's worth of queries on every page.
    """
    return Response(_inbox(request.user))


@api_view(["GET"])
@permission_classes([IsStaff])
def stats(request):
    """Counts for the dashboard overview, in one round trip.

    Each table is read once, with every figure it contributes (a total, a
    filtered total, one per country) taken as conditional counts in the same
    query, rather than one COUNT per figure.
    """
    from scholarships.models import Scholarship, Student

    now = timezone.now()
    last_30 = now - timezone.timedelta(days=30)
    user = request.user

    can_see_giving = policy.can(user, "donations", "view")
    succeeded = Donation.objects.filter(status=Donation.DonationStatus.SUCCEEDED)
    if not can_see_giving:
        succeeded = succeeded.none()
    giving = succeeded.aggregate(
        total=Sum("amount_cents"),
        total_30=Sum("amount_cents", filter=Q(created_at__gte=last_30)),
        count=Count("id"),
        count_30=Count("id", filter=Q(created_at__gte=last_30)),
    )

    def tally(model, resource, base=None, by_country=False):
        """Count rows this person can see: in total, and per country if asked."""
        empty = {"all": 0, **({code: 0 for code, _ in COUNTRIES} if by_country else {})}
        if not policy.can(user, resource, "view"):
            return empty
        rows = policy.scope(user, model.objects.all(), resource)
        if base is not None:
            rows = rows.filter(base)
        figures = {"all": Count("id")}
        if by_country:
            figures.update({code: Count("id", filter=Q(country=code)) for code, _ in COUNTRIES})
        return rows.aggregate(**figures)

    volunteers = tally(VolunteerApplication, "volunteers", by_country=True)
    mentors = tally(Mentor, "mentors", Q(is_active=True), by_country=True)
    mentees = tally(Mentee, "mentees", Q(is_active=True), by_country=True)
    projects = tally(ScienceFairProject, "projects", by_country=True)
    scholarships = tally(Scholarship, "scholarships")
    students = tally(Student, "students")
    # The map says "students on bursary", and one student can have several, so
    # it counts people with a running bursary in each country, not awards.
    on_bursary = (
        policy.scope(user, Scholarship.objects.all(), "scholarships")
        .filter(status__in=Scholarship.LIVE)
        .aggregate(**{
            code: Count("student", filter=Q(country=code), distinct=True) for code, _ in COUNTRIES
        })
        if policy.can(user, "scholarships", "view")
        else {code: 0 for code, _ in COUNTRIES}
    )
    schools = tally(School, "schools", by_country=True)
    news = tally(NewsStory, "news")
    news_published = tally(NewsStory, "news", Q(is_published=True))

    return Response(
        {
            "inbox": _inbox(user),
            "totals": {
                "volunteers": volunteers["all"],
                "contact": tally(ContactMessage, "contact-messages")["all"],
                "proposals": tally(ProjectProposal, "proposals")["all"],
                "subscribers": tally(NewsletterSubscriber, "subscribers", Q(status="subscribed"))["all"],
                "mentors": mentors["all"],
                "mentees": mentees["all"],
                "pairings": tally(MentorshipPairing, "pairings", Q(status="active"))["all"],
                "projects": projects["all"],
                "schools": schools["all"],
                "scholarships": scholarships["all"],
                "students": students["all"],
                "news": news["all"],
                "news_published": news_published["all"],
                "team": tally(TeamMember, "team", Q(is_published=True))["all"],
                "issues": tally(MagazineIssue, "magazine")["all"],
            },
            "giving": {
                "total_cents": giving["total"] or 0,
                "last_30_cents": giving["total_30"] or 0,
                "count": giving["count"],
                "count_30": giving["count_30"],
                "currency": (succeeded.values_list("currency", flat=True).first() or "usd").upper(),
            },
            "schools_by_country": {code: schools[code] for code, _ in COUNTRIES},
            # Per-country figures for the map on the overview. Counted through
            # the same scope as everything else, so a country-scoped user does
            # not see totals for rows they cannot open.
            "by_country": [
                {
                    "code": code,
                    "label": label,
                    "mentees": mentees[code],
                    "mentors": mentors[code],
                    "projects": projects[code],
                    "volunteers": volunteers[code],
                    "scholarships": on_bursary[code],
                }
                for code, label in COUNTRIES
            ],
            "volunteers_by_interest": list(
                policy.scope(user, VolunteerApplication.objects.all(), "volunteers").values("interest")
                .annotate(count=Count("id"))
                .order_by("-count")
            ) if policy.can(user, "volunteers", "view") else [],
            "projects_by_stage": list(
                policy.scope(user, ScienceFairProject.objects.all(), "projects")
                .values("stage").annotate(count=Count("id")).order_by("-count")
            ) if policy.can(user, "projects", "view") else [],
        }
    )


# ---------------------------------------------------------------- CRUD


class StaffViewSet(ExportableMixin, LoggedViewSetMixin, viewsets.ModelViewSet):
    """
    Base for every dashboard resource.

    Two layers, both required. `ResourcePermission` decides whether the action
    is allowed at all; `get_queryset` narrows the rows to the ones this person's
    country covers. Neither is sufficient alone — without scoping, a Uganda
    coordinator allowed to view mentees would see South Sudan's too.
    """

    permission_classes = [ResourcePermission]
    resource: str = ""

    def get_queryset(self):
        return policy.scope(self.request.user, super().get_queryset(), self.resource)


class VolunteerApplicationViewSet(StaffViewSet):
    queryset = VolunteerApplication.objects.all()
    resource = "volunteers"
    serializer_class = s.VolunteerApplicationAdminSerializer
    filterset_fields = ["status", "interest", "is_published", "country"]
    search_fields = ["name", "email", "phone", "message", "role", "bio"]
    ordering_fields = ["created_at", "name", "status", "order"]
    ordering = ["-created_at"]


class ContactMessageViewSet(StaffViewSet):
    queryset = ContactMessage.objects.all()
    resource = "contact-messages"
    serializer_class = s.ContactMessageAdminSerializer
    filterset_fields = ["status"]
    search_fields = ["name", "email", "topic", "message"]
    ordering_fields = ["created_at", "name", "status"]
    ordering = ["-created_at"]


class ProjectProposalViewSet(StaffViewSet):
    queryset = ProjectProposal.objects.all()
    resource = "proposals"
    serializer_class = s.ProjectProposalAdminSerializer
    filterset_fields = ["status", "category", "district"]
    search_fields = ["project_title", "student_name", "school", "teacher_mentor", "summary"]
    ordering_fields = ["created_at", "school", "status"]
    ordering = ["-created_at"]


class NewsletterSubscriberViewSet(StaffViewSet):
    queryset = NewsletterSubscriber.objects.all()
    resource = "subscribers"
    serializer_class = s.NewsletterSubscriberAdminSerializer
    filterset_fields = ["status"]
    search_fields = ["email", "source"]
    ordering_fields = ["created_at", "email", "status"]
    ordering = ["-created_at"]


class DonationViewSet(StaffViewSet):
    """Every gift, however it arrived.

    A Stripe row is a copy of their record and the serializer refuses to change
    it. A gift recorded by hand — a cheque, a transfer, a pledge — is written
    and corrected here, because nowhere else knows about it.
    """

    permission_classes = [ResourcePermission]
    resource = "donations"
    queryset = Donation.objects.select_related("recorded_by")
    serializer_class = s.DonationAdminSerializer
    filterset_fields = ["status", "livemode", "currency", "source", "gift_type", "country"]
    search_fields = ["donor_name", "donor_email", "stripe_session_id", "designation", "notes"]
    ordering_fields = ["received_on", "created_at", "amount_cents"]
    ordering = ["-received_on", "-created_at"]

    def perform_create(self, serializer):
        # Who wrote it down comes from the session, never from the client.
        serializer.save(recorded_by=self.request.user)


class NewsStoryViewSet(StaffViewSet):
    queryset = NewsStory.objects.prefetch_related("gallery", "links", "days")
    resource = "news"
    serializer_class = s.NewsStoryAdminSerializer
    filterset_fields = ["is_published", "category"]
    search_fields = ["title", "excerpt", "body", "slug"]
    ordering_fields = ["date", "title", "created_at"]
    ordering = ["-date"]


class SiteStatViewSet(StaffViewSet):
    resource = "stats"
    queryset = SiteStat.objects.all()
    serializer_class = s.SiteStatAdminSerializer
    filterset_fields = ["is_published"]
    search_fields = ["label", "note"]
    ordering = ["order"]


class ProgrammeViewSet(StaffViewSet):
    queryset = Programme.objects.all()
    resource = "programmes"
    serializer_class = s.ProgrammeAdminSerializer
    filterset_fields = ["is_published", "country"]
    search_fields = ["name", "tagline", "summary", "slug"]
    ordering_fields = ["order", "name"]
    ordering = ["order", "name"]


class PageBlockFilter(django_filters.FilterSet):
    """
    The page filter is called `section`, not `page`.

    `page` is what the paginator uses. Exposing a field filter under the same
    name meant every request the list makes — which always carries `page=1` —
    was read as "blocks whose page is literally 1", and the screen came back
    empty with 389 rows sitting in the table.
    """

    section = django_filters.CharFilter(field_name="page", lookup_expr="iexact")

    class Meta:
        model = PageBlock
        fields = ["is_published", "country"]


class PageBlockViewSet(StaffViewSet):
    """Copy on the hand-built pages. Filtered by page, because nobody edits
    'all blocks' — they edit the About page."""

    queryset = PageBlock.objects.all()
    resource = "page-blocks"
    serializer_class = s.PageBlockAdminSerializer
    filterset_class = PageBlockFilter
    search_fields = ["page", "key", "value", "label"]
    ordering_fields = ["page", "key"]
    ordering = ["page", "key"]


class TeamMemberViewSet(StaffViewSet):
    queryset = TeamMember.objects.all()
    resource = "team"
    serializer_class = s.TeamMemberAdminSerializer
    filterset_fields = ["group", "is_published"]
    search_fields = ["name", "role", "bio"]
    ordering_fields = ["order", "name", "group"]
    ordering = ["group", "order", "name"]


class MagazineIssueViewSet(StaffViewSet):
    queryset = MagazineIssue.objects.prefetch_related("stories")
    resource = "magazine"
    serializer_class = s.MagazineIssueAdminSerializer
    filterset_fields = ["status"]
    search_fields = ["name", "label", "summary"]
    ordering_fields = ["order", "issue_id"]
    ordering = ["order", "-issue_id"]


class SchoolViewSet(StaffViewSet):
    queryset = School.objects.all()
    resource = "schools"
    serializer_class = s.SchoolAdminSerializer
    filterset_fields = ["level", "country", "region", "status"]
    search_fields = ["name", "district", "region", "phone"]
    ordering_fields = ["name", "district", "created_at"]
    ordering = ["name"]

    def export_detail_tables(self, obj):
        """Everything the Foundation does at this school, on one sheet."""
        return [
            (
                "Bursaries at this school",
                [("reference", "Ref"), ("student", "Student"), ("level", "Level"),
                 ("status", "Status")],
                [
                    {"reference": s.reference, "student": s.student_name,
                     "level": s.get_level_display(),
                     "status": s.get_status_display()}
                    for s in obj.scholarships.select_related("student").order_by("student__name")
                ],
            ),
            (
                "Science Fair projects",
                [("title", "Project"), ("stage", "Stage")],
                [
                    {"title": p.title, "stage": p.get_stage_display()}
                    for p in obj.science_fair_projects.order_by("title")
                ],
            ),
            (
                "Where money is sent",
                [("method", "Method"), ("code", "Code"), ("bank", "Bank"),
                 ("account", "Account number"), ("primary", "Default")],
                [
                    {"method": d.get_method_display(), "code": d.payment_code,
                     "bank": d.bank_name, "account": d.bank_account_number,
                     "primary": "Yes" if d.is_primary else ""}
                    for d in obj.payment_details.all()
                ],
            ),
        ]


class SchoolPaymentDetailViewSet(StaffViewSet):
    queryset = SchoolPaymentDetail.objects.select_related("school")
    resource = "school-payment-details"
    serializer_class = s.SchoolPaymentDetailAdminSerializer
    filterset_fields = ["school", "method", "is_primary", "is_active"]
    search_fields = [
        "school__name", "payment_code", "bank_name",
        "bank_account_name", "bank_account_number",
    ]
    ordering_fields = ["school__name", "method", "created_at"]
    ordering = ["school__name", "-is_primary"]


class CohortViewSet(StaffViewSet):
    queryset = Cohort.objects.all()
    resource = "cohorts"
    serializer_class = s.CohortAdminSerializer
    filterset_fields = ["is_active"]
    search_fields = ["name", "notes"]
    ordering_fields = ["starts_on", "name"]
    ordering = ["-starts_on", "name"]


class MentorViewSet(StaffViewSet):
    queryset = Mentor.objects.all()
    resource = "mentors"
    serializer_class = s.MentorAdminSerializer
    filterset_fields = ["is_active", "mode", "country"]
    search_fields = ["name", "email", "profession", "organisation", "expertise"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]


class MenteeViewSet(StaffViewSet):
    queryset = Mentee.objects.select_related("school", "office")
    resource = "mentees"
    serializer_class = s.MenteeAdminSerializer
    filterset_fields = ["is_active", "country", "district", "school"]
    search_fields = ["name", "email", "school__name", "district"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]


class MentorshipPairingViewSet(StaffViewSet):
    queryset = MentorshipPairing.objects.select_related("mentor", "mentee", "cohort")
    resource = "pairings"
    serializer_class = s.MentorshipPairingAdminSerializer
    filterset_fields = ["status", "cohort", "mentor", "mentee"]
    search_fields = ["mentor__name", "mentee__name", "notes"]
    ordering_fields = ["created_at", "started_on"]
    ordering = ["-created_at"]


class ScienceFairProjectViewSet(StaffViewSet):
    queryset = ScienceFairProject.objects.select_related("cohort", "school")
    resource = "projects"
    serializer_class = s.ScienceFairProjectAdminSerializer
    filterset_fields = ["stage", "category", "cohort", "district", "school"]
    search_fields = ["title", "school__name", "teacher_mentor", "notes"]
    ordering_fields = ["created_at", "title", "review_score"]
    ordering = ["-created_at"]


class ProjectAwardViewSet(StaffViewSet):
    """What students received for their projects."""

    queryset = ProjectAward.objects.select_related("project")
    resource = "project-awards"
    serializer_class = s.ProjectAwardAdminSerializer
    filterset_fields = ["kind", "is_delivered", "project"]
    search_fields = ["title", "description", "awarded_by", "project__title"]
    ordering_fields = ["awarded_on", "created_at", "title"]
    ordering = ["-awarded_on", "-created_at"]


class UserViewSet(StaffViewSet):
    """Staff accounts. Superusers only — see get_queryset."""

    queryset = User.objects.all()
    resource = "users"
    serializer_class = s.UserAdminSerializer
    search_fields = ["username", "email", "first_name", "last_name"]
    ordering_fields = ["username", "date_joined"]
    ordering = ["username"]

    def get_queryset(self):
        # Anyone with dashboard access can see who else has it; only a
        # superuser should be able to change accounts.
        return super().get_queryset()

    def _guard(self, request):
        if not request.user.is_superuser:
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Only a superuser can change staff accounts.")

    def create(self, request, *args, **kwargs):
        self._guard(request)
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        self._guard(request)
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        self._guard(request)
        return super().partial_update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        self._guard(request)
        return super().destroy(request, *args, **kwargs)
