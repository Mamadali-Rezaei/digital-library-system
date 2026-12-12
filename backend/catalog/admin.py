
from django.contrib import admin

from .models import (
    Author,
    Publisher,
    Category,
    Tag,
)


def can_manage_catalog(user):
    if not user.is_authenticated or not user.is_staff:
        return False

    if user.is_superuser:
        return True

    role = getattr(user, "role", None)

    return role is not None and role.code in {
        "SYSTEM_ADMIN",
        "LIBRARIAN",
    }


class CatalogAdminMixin:

    def has_module_permission(self, request):
        return can_manage_catalog(request.user)

    def has_view_permission(self, request, obj=None):
        return can_manage_catalog(request.user)

    def has_add_permission(self, request):
        return can_manage_catalog(request.user)

    def has_change_permission(self, request, obj=None):
        return can_manage_catalog(request.user)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Author)
class AuthorAdmin(CatalogAdminMixin, admin.ModelAdmin):

    list_display = (
        "name",
    )

    search_fields = (
        "name",
    )

    ordering = (
        "name",
    )

    list_per_page = 25


@admin.register(Publisher)
class PublisherAdmin(CatalogAdminMixin, admin.ModelAdmin):

    list_display = (
        "name",
    )

    search_fields = (
        "name",
    )

    ordering = (
        "name",
    )

    list_per_page = 25


@admin.register(Category)
class CategoryAdmin(CatalogAdminMixin, admin.ModelAdmin):

    list_display = (
        "name",
        "parent_category",
    )

    list_filter = (
        "parent_category",
    )

    search_fields = (
        "name",
        "parent_category__name",
    )

    ordering = (
        "name",
    )

    list_per_page = 25


@admin.register(Tag)
class TagAdmin(CatalogAdminMixin, admin.ModelAdmin):

    list_display = (
        "name",
    )

    search_fields = (
        "name",
    )

    ordering = (
        "name",
    )

    list_per_page = 25
