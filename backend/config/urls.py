from django.contrib import admin
from django.urls import path, include


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/resources/", include("resources.urls")),
    path("api/", include("catalog.urls")),
]