from django.urls import path

from .views import (
    ResourceListCreateView,
    ResourceCoverView,
)

urlpatterns = [
    # نمایش فهرست منابع و ثبت منبع جدید
    path(
        "",
        ResourceListCreateView.as_view(),
        name="resource-list-create"
    ),

    # دریافت تصویر جلد یک ویرایش
    path(
        "<int:edition_id>/cover/",
        ResourceCoverView.as_view(),
        name="resource-cover"
    ),
]