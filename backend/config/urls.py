
from django.contrib import admin
from django.urls import path, include
from resources.views import Catalog, ResourceCover

urlpatterns = [
    path('api/resources/', Catalog.as_view(), name='catalog'),
    path('api/resources/<int:pk>/cover/', ResourceCover.as_view(), name='resource-cover'),
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
]
