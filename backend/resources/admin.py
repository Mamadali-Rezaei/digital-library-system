
import csv

from django.contrib import admin
from django.http import HttpResponse
from django.utils.html import format_html

from .models import (
    Resource,
    ResourceAuthor,
    Edition,
    EditionPublisher,
    FileVersion,
)


def can_manage_resources(user):
    if not user.is_authenticated or not user.is_staff:
        return False

    if user.is_superuser:
        return True

    role = getattr(user, "role", None)

    return role is not None and role.code in {
        "SYSTEM_ADMIN",
        "LIBRARIAN",
    }


class ResourceAdminMixin:

    def has_module_permission(self, request):
        return can_manage_resources(request.user)

    def has_view_permission(self, request, obj=None):
        return can_manage_resources(request.user)

    def has_add_permission(self, request):
        return can_manage_resources(request.user)

    def has_change_permission(self, request, obj=None):
        return can_manage_resources(request.user)

    def has_delete_permission(self, request, obj=None):
        # حذف دائمی از پنل مجاز نیست.
        return False


def export_selected_csv(modeladmin, request, queryset):
    response = HttpResponse(
        content_type="text/csv; charset=utf-8"
    )
    response["Content-Disposition"] = (
        'attachment; filename="selected_records.csv"'
    )

    # BOM برای نمایش صحیح حروف فارسی در Excel
    response.write("\ufeff")

    writer = csv.writer(response)

    writer.writerow(
        [field.name for field in modeladmin.model._meta.fields]
    )

    for obj in queryset:
        writer.writerow(
            [
                getattr(obj, field.name)
                for field in modeladmin.model._meta.fields
            ]
        )

    return response


export_selected_csv.short_description = "Export selected records to CSV"


def soft_delete_resources(modeladmin, request, queryset):
    updated = queryset.filter(is_deleted=False).update(
        is_deleted=True
    )

    modeladmin.message_user(
        request,
        f"{updated} resource(s) soft-deleted successfully."
    )


soft_delete_resources.short_description = "Soft-delete selected resources"


def restore_resources(modeladmin, request, queryset):
    updated = queryset.filter(is_deleted=True).update(
        is_deleted=False
    )

    modeladmin.message_user(
        request,
        f"{updated} resource(s) restored successfully."
    )


restore_resources.short_description = "Restore selected resources"


def soft_delete_editions(modeladmin, request, queryset):
    updated = queryset.filter(is_deleted=False).update(
        is_deleted=True
    )

    modeladmin.message_user(
        request,
        f"{updated} edition(s) soft-deleted successfully."
    )


soft_delete_editions.short_description = "Soft-delete selected editions"


def restore_editions(modeladmin, request, queryset):
    updated = queryset.filter(is_deleted=True).update(
        is_deleted=False
    )

    modeladmin.message_user(
        request,
        f"{updated} edition(s) restored successfully."
    )


restore_editions.short_description = "Restore selected editions"


def soft_delete_file_versions(modeladmin, request, queryset):
    # نسخه جاری را نمی‌توان حذف نرم کرد؛
    # ابتدا باید نسخه دیگری جایگزین آن شود.
    eligible = queryset.filter(
        is_deleted=False,
        is_current=False,
    )

    updated = eligible.update(is_deleted=True)

    modeladmin.message_user(
        request,
        (
            f"{updated} file version(s) soft-deleted. "
            "Current versions were not deleted."
        )
    )


soft_delete_file_versions.short_description = (
    "Soft-delete selected non-current file versions"
)


def restore_file_versions(modeladmin, request, queryset):
    updated = queryset.filter(
        is_deleted=True,
        is_current=False,
    ).update(is_deleted=False)

    modeladmin.message_user(
        request,
        f"{updated} file version(s) restored."
    )


restore_file_versions.short_description = (
    "Restore selected file versions"
)


@admin.register(Resource)
class ResourceAdmin(ResourceAdminMixin, admin.ModelAdmin):

    list_display = (
        "title",
        "resource_type",
        "publication_status",
        "access_policy",
        "language",
        "publication_year_display",
        "concurrency_version",
        "is_deleted",
    )

    list_filter = (
        "resource_type",
        "publication_status",
        "access_policy",
        "language",
        "publication_year",
        "calendar_type",
        "is_deleted",
        "created_at",
    )

    search_fields = (
        "title",
        "description",
        "authors__name",
        "categories__name",
        "tags__name",
        "editions__isbn",
        "editions__publishers__name",
    )

    ordering = (
        "title",
    )

    date_hierarchy = "created_at"

    list_per_page = 25

    list_select_related = (
        "created_by",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
        "concurrency_version",
    )

    actions = (
        soft_delete_resources,
        restore_resources,
        export_selected_csv,
    )

    @admin.display(description="Publication year")
    def publication_year_display(self, obj):
        if obj.publication_year is None:
            return "-"

        return format_html(
            "{} ({})",
            obj.publication_year,
            obj.get_calendar_type_display(),
        )

    def get_queryset(self, request):
        return super().get_queryset(request).distinct()


@admin.register(ResourceAuthor)
class ResourceAuthorAdmin(ResourceAdminMixin, admin.ModelAdmin):

    list_display = (
        "resource",
        "author",
        "author_order",
    )

    search_fields = (
        "resource__title",
        "author__name",
    )

    list_filter = (
        "author",
    )

    ordering = (
        "resource",
        "author_order",
    )

    list_per_page = 25

    list_select_related = (
        "resource",
        "author",
    )

    actions = (
        export_selected_csv,
    )


@admin.register(Edition)
class EditionAdmin(ResourceAdminMixin, admin.ModelAdmin):

    list_display = (
        "resource",
        "library_edition_number",
        "edition_number",
        "printing_number",
        "publication_year_display",
        "publication_status",
        "is_deleted",
    )

    list_filter = (
        "publication_status",
        "publication_year",
        "calendar_type",
        "is_deleted",
        "publishers",
    )

    search_fields = (
        "resource__title",
        "isbn",
        "edition_number",
        "printing_number",
        "library_edition_number",
        "publishers__name",
    )

    ordering = (
        "resource",
        "library_edition_number",
    )

    list_per_page = 25

    list_select_related = (
        "resource",
    )

    readonly_fields = (
        "library_edition_number",
    )

    actions = (
        soft_delete_editions,
        restore_editions,
        export_selected_csv,
    )

    @admin.display(description="Publication year")
    def publication_year_display(self, obj):
        if obj.publication_year is None:
            return "-"

        return format_html(
            "{} ({})",
            obj.publication_year,
            obj.get_calendar_type_display(),
        )

    def get_queryset(self, request):
        return super().get_queryset(request).distinct()


@admin.register(EditionPublisher)
class EditionPublisherAdmin(ResourceAdminMixin, admin.ModelAdmin):

    list_display = (
        "edition",
        "publisher",
    )

    search_fields = (
        "edition__resource__title",
        "publisher__name",
        "edition__isbn",
    )

    list_filter = (
        "publisher",
    )

    list_per_page = 25

    list_select_related = (
        "edition",
        "publisher",
        "edition__resource",
    )

    actions = (
        export_selected_csv,
    )


@admin.register(FileVersion)
class FileVersionAdmin(ResourceAdminMixin, admin.ModelAdmin):

    list_display = (
        "resource",
        "version_number",
        "is_current",
        "processing_status",
        "file_type_display",
        "file_size_display",
        "created_by",
        "created_at",
        "is_deleted",
    )

    list_filter = (
        "processing_status",
        "is_current",
        "is_deleted",
        "created_by",
        "created_at",
    )

    search_fields = (
        "resource__title",
        "file_hash",
        "created_by__username",
        "version_number",
    )

    ordering = (
        "resource",
        "-version_number",
    )

    date_hierarchy = "created_at"

    list_per_page = 25

    list_select_related = (
        "resource",
        "created_by",
    )

    readonly_fields = (
        "created_at",
        "file_hash",
        "file_type_display",
        "file_size_display",
    )

    actions = (
        soft_delete_file_versions,
        restore_file_versions,
        export_selected_csv,
    )

    @admin.display(description="File type")
    def file_type_display(self, obj):
        if not obj.file:
            return "-"

        name = obj.file.name
        if "." not in name:
            return "Unknown"

        return name.rsplit(".", 1)[-1].upper()

    @admin.display(description="File size")
    def file_size_display(self, obj):
        if not obj.file:
            return "-"

        try:
            size = obj.file.size
        except (OSError, ValueError):
            return "Unavailable"

        if size < 1024:
            return f"{size} B"

        if size < 1024 ** 2:
            return f"{size / 1024:.2f} KB"

        if size < 1024 ** 3:
            return f"{size / (1024 ** 2):.2f} MB"

        return f"{size / (1024 ** 3):.2f} GB"
