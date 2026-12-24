
import csv

from django.contrib import admin
from django.db import models
from django.db.models import Exists, OuterRef, Q
from django.http import HttpResponse
from django.utils.html import format_html

from .models import (
    Edition,
    EditionPublisher,
    EditionTranslator,
    FileVersion,
    Resource,
    ResourceAuthor,
)


def can_manage_resources(user):
    """بررسی دسترسی مدیر کتابخانه به بخش مدیریت منابع."""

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
    """محدود کردن دسترسی پنل مدیریت به مدیر سیستم و کتابدار."""

    def has_module_permission(self, request):
        return can_manage_resources(request.user)

    def has_view_permission(self, request, obj=None):
        return can_manage_resources(request.user)

    def has_add_permission(self, request):
        return can_manage_resources(request.user)

    def has_change_permission(self, request, obj=None):
        return can_manage_resources(request.user)

    def has_delete_permission(self, request, obj=None):
        # حذف دائمی از پنل مدیریت مجاز نیست.
        # برای حذف اطلاعات فقط از عملیات حذف نرم استفاده می‌کنیم.
        return False


def _safe_csv_value(value):
    """جلوگیری از اجرای ناخواسته فرمول هنگام باز کردن فایل CSV."""

    value = str(value) if value is not None else ""

    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"

    return value


@admin.action(description="خروجی گرفتن از اطلاعات انتخاب‌شده (CSV)")
def export_selected_csv(modeladmin, request, queryset):
    response = HttpResponse(
        content_type="text/csv; charset=utf-8"
    )
    response["Content-Disposition"] = (
        'attachment; filename="selected_records.csv"'
    )

    # برای نمایش صحیح حروف فارسی در نرم‌افزارهای صفحه‌گسترده
    response.write("\ufeff")

    writer = csv.writer(response)
    fields = modeladmin.model._meta.fields

    writer.writerow(
        [field.name for field in fields]
    )

    for obj in queryset:
        writer.writerow(
            [
                _safe_csv_value(getattr(obj, field.name))
                for field in fields
            ]
        )

    return response


@admin.action(description="حذف نرم منابع انتخاب‌شده")
def soft_delete_resources(modeladmin, request, queryset):
    updated = queryset.filter(is_deleted=False).update(
        is_deleted=True
    )

    modeladmin.message_user(
        request,
        f"{updated} منبع با موفقیت حذف نرم شد."
    )


@admin.action(description="بازیابی منابع انتخاب‌شده")
def restore_resources(modeladmin, request, queryset):
    updated = queryset.filter(is_deleted=True).update(
        is_deleted=False
    )

    modeladmin.message_user(
        request,
        f"{updated} منبع با موفقیت بازیابی شد."
    )


@admin.action(description="حذف نرم ویرایش‌های انتخاب‌شده")
def soft_delete_editions(modeladmin, request, queryset):
    updated = queryset.filter(is_deleted=False).update(
        is_deleted=True
    )

    modeladmin.message_user(
        request,
        f"{updated} ویرایش با موفقیت حذف نرم شد."
    )


@admin.action(description="بازیابی ویرایش‌های انتخاب‌شده")
def restore_editions(modeladmin, request, queryset):
    updated = queryset.filter(is_deleted=True).update(
        is_deleted=False
    )

    modeladmin.message_user(
        request,
        f"{updated} ویرایش با موفقیت بازیابی شد."
    )


@admin.action(description="حذف نرم نسخه‌های فایل انتخاب‌شده")
def soft_delete_file_versions(modeladmin, request, queryset):
    # نسخه‌های قدیمی همیشه قابل حذف نرم هستند.
    # نسخه جاری فقط در صورت حذف ویرایش یا منبع والد قابل حذف است.
    eligible_condition = (
        Q(is_current=False)
        | Q(edition__is_deleted=True)
        | Q(edition__resource__is_deleted=True)
    )

    eligible = queryset.filter(
        is_deleted=False
    ).filter(eligible_condition)

    updated = eligible.update(is_deleted=True)

    skipped = queryset.filter(
        is_deleted=False
    ).exclude(eligible_condition).count()

    modeladmin.message_user(
        request,
        (
            f"{updated} نسخه فایل حذف نرم شد. "
            f"{skipped} نسخه جاری به دلیل فعال بودن ویرایش و منبع والد حذف نشد."
        )
    )


@admin.action(description="بازیابی نسخه‌های فایل انتخاب‌شده")
def restore_file_versions(modeladmin, request, queryset):
    # بررسی می‌کنیم که برای ویرایش، نسخه جاری فعال دیگری وجود نداشته باشد.
    active_current_version = FileVersion.objects.filter(
        edition_id=OuterRef("edition_id"),
        is_current=True,
        is_deleted=False,
    ).exclude(
        pk=OuterRef("pk")
    )

    # نسخه‌های قدیمی در هر شرایطی قابل بازیابی‌اند.
    # نسخه جاری فقط در صورت نبود نسخه جاری فعال دیگر بازیابی می‌شود.
    eligible_condition = (
        Q(is_current=False)
        | ~Exists(active_current_version)
    )

    eligible = queryset.filter(
        is_deleted=True
    ).filter(eligible_condition)

    updated = eligible.update(is_deleted=False)

    skipped = queryset.filter(
        is_deleted=True
    ).exclude(eligible_condition).count()

    modeladmin.message_user(
        request,
        (
            f"{updated} نسخه فایل بازیابی شد. "
            f"{skipped} نسخه به دلیل وجود نسخه جاری فعال برای همان ویرایش بازیابی نشد."
        )
    )


@admin.register(Resource)
class ResourceAdmin(ResourceAdminMixin, admin.ModelAdmin):

    list_display = (
        "title",
        "resource_type",
        "concurrency_version",
        "is_deleted",
    )

    list_filter = (
        "resource_type",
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

    ordering = ("title",)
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

    list_filter = ("author",)
    ordering = ("resource", "author_order")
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
        "language",
        "access_policy",
        "publication_status",
        "is_deleted",
    )

    list_filter = (
        "publication_status",
        "access_policy",
        "language",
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
        "translators__name",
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

    @admin.display(description="سال انتشار")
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

    list_filter = ("publisher",)
    list_per_page = 25

    list_select_related = (
        "edition",
        "publisher",
        "edition__resource",
    )

    actions = (
        export_selected_csv,
    )


@admin.register(EditionTranslator)
class EditionTranslatorAdmin(ResourceAdminMixin, admin.ModelAdmin):

    list_display = (
        "edition",
        "translator",
        "translator_order",
    )

    search_fields = (
        "edition__resource__title",
        "translator__name",
    )

    list_filter = ("translator",)
    ordering = ("edition", "translator_order")
    list_per_page = 25

    list_select_related = (
        "edition",
        "translator",
        "edition__resource",
    )

    actions = (
        export_selected_csv,
    )


@admin.register(FileVersion)
class FileVersionAdmin(ResourceAdminMixin, admin.ModelAdmin):

    list_display = (
        "edition",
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
        "edition__resource__title",
        "edition__isbn",
        "file_hash",
        "created_by__username",
        "version_number",
    )

    ordering = (
        "edition",
        "-version_number",
    )

    date_hierarchy = "created_at"
    list_per_page = 25

    list_select_related = (
        "edition",
        "edition__resource",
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

    @admin.display(description="نوع فایل")
    def file_type_display(self, obj):
        if not obj.file:
            return "-"

        name = obj.file.name

        if "." not in name:
            return "نامشخص"

        return name.rsplit(".", 1)[-1].upper()

    @admin.display(description="حجم فایل")
    def file_size_display(self, obj):
        if not obj.file:
            return "-"

        try:
            size = obj.file.size
        except (OSError, ValueError):
            return "نامشخص"

        if size < 1024:
            return f"{size} بایت"

        if size < 1024 ** 2:
            return f"{size / 1024:.2f} کیلوبایت"

        if size < 1024 ** 3:
            return f"{size / (1024 ** 2):.2f} مگابایت"

        return f"{size / (1024 ** 3):.2f} گیگابایت"
