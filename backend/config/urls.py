
from django.contrib import admin
from django.urls import include, path


urlpatterns = [
    path("admin/", admin.site.urls),

    path("api/accounts/", include("apps.accounts.urls")),
    path("api/schools/", include("apps.schools.urls")),
    path("api/subscriptions/", include("apps.subscriptions.urls")),
    path(
        "api/platform-payments/",
        include("apps.platform_payments.urls"),
    ),
]
