from django.contrib import admin

from core.admin_site import admin_site

from .models import Event, EventAttendee, EventFeedback, EventRefund, EventSession, EventTask


@admin.register(Event, site=admin_site)
class EventAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "stage", "starts_on", "venue", "country")
    list_filter = ("stage", "kind", "country")
    search_fields = ("name", "theme", "venue")
    date_hierarchy = "starts_on"


@admin.register(EventTask, site=admin_site)
class EventTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "event", "phase", "owner", "is_done")
    list_filter = ("phase", "is_done")


@admin.register(EventSession, site=admin_site)
class EventSessionAdmin(admin.ModelAdmin):
    list_display = ("title", "event", "starts_at", "speaker", "status")


@admin.register(EventAttendee, site=admin_site)
class EventAttendeeAdmin(admin.ModelAdmin):
    list_display = ("name", "event", "role", "status", "school")
    list_filter = ("role", "status")
    search_fields = ("name", "organisation")


@admin.register(EventRefund, site=admin_site)
class EventRefundAdmin(admin.ModelAdmin):
    list_display = ("name", "event", "amount", "currency", "signed")


@admin.register(EventFeedback, site=admin_site)
class EventFeedbackAdmin(admin.ModelAdmin):
    list_display = ("event", "role", "overall", "come_again", "mentoring")
