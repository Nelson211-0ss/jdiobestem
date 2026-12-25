"""
Public URLconf — the API only.

The dashboard is not reachable here. `core.middleware.AdminSubdomainMiddleware`
swaps in `config.admin_urls` when the request arrives on the admin host, which
keeps /admin off the API hostname entirely rather than merely unlinked.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

urlpatterns = [
    # Before the API's own patterns, which have nothing under this name.
    path("api/connector/", include("connector.urls")),
    path("api/", include("api.urls")),
    path("", include("connector.root_urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
