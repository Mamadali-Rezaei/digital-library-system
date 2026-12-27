
import mimetypes
from pathlib import Path

from django.db.models import Prefetch, Q
from django.http import FileResponse, Http404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import (
    MultiPartParser,
    FormParser,
    JSONParser,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Edition, FileVersion, ResourceAuthor
from .permissions import IsLibrarianOrSystemAdminOrReadOnly
from .serializers import ResourceCreateSerializer


class ResourcePagination(PageNumberPagination):
    """تنظیم صفحه‌بندی فهرست منابع."""

    page_size = 8
    page_size_query_param = "page_size"
    max_page_size = 50


def get_visible_editions(request):
    """دریافت ویرایش‌هایی که کاربر مجاز به مشاهده آن‌ها است."""

    editions = Edition.objects.filter(
        is_deleted=False,
        publication_status=Edition.PublicationStatus.PUBLISHED,
        resource__is_deleted=False,
    )

    # منابع عمومی برای همه کاربران قابل مشاهده هستند.
    visible_policy = Q(
        access_policy=Edition.AccessPolicy.PUBLIC
    )

    # منابع مخصوص کاربران ثبت‌نام‌شده فقط برای کاربران واردشده قابل مشاهده‌اند.
    if request.user.is_authenticated:
        visible_policy |= Q(
            access_policy=Edition.AccessPolicy.REGISTERED
        )

    # منابع اشتراکی و محرمانه تا زمان پیاده‌سازی مجوزهای اختصاصی نمایش داده نمی‌شوند.
    return editions.filter(visible_policy)


@method_decorator(never_cache, name="dispatch")
class ResourceListCreateView(APIView):
    """نمایش کاتالوگ و ثبت منبع جدید."""

    permission_classes = [IsLibrarianOrSystemAdminOrReadOnly]
    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser,
    ]

    def get(self, request):
        """دریافت فهرست ویرایش‌های منتشرشده و مجاز."""

        editions = (
            get_visible_editions(request)
            .select_related("resource")
            .prefetch_related(
                "resource__categories",
                "resource__tags",
                Prefetch(
                    "resource__resource_authors",
                    queryset=ResourceAuthor.objects.select_related(
                        "author"
                    ).order_by("author_order"),
                ),
                "publishers",
                "translators",
                Prefetch(
                    "file_versions",
                    queryset=FileVersion.objects.filter(
                        is_deleted=False,
                        is_current=True,
                    ),
                ),
            )
            .order_by("-id")
        )

        # صفحه‌بندی نتایج برای جلوگیری از بازگرداندن حجم زیاد اطلاعات.
        paginator = ResourcePagination()
        page = paginator.paginate_queryset(
            editions,
            request,
            view=self,
        )

        results = []

        for edition in page:
            resource = edition.resource

            current_file = next(
                iter(edition.file_versions.all()),
                None,
            )

            file_format = None

            if current_file:
                file_format = Path(
                    current_file.file.name
                ).suffix.lstrip(".").upper()

            results.append({
                "resource_id": resource.pk,
                "edition_id": edition.pk,
                "title": resource.title,
                "resource_description": resource.description,
                "edition_description": edition.description,
                "authors": [
                    link.author.name
                    for link in resource.resource_authors.all()
                ],
                "categories": [
                    category.name
                    for category in resource.categories.all()
                ],
                "tags": [
                    tag.name
                    for tag in resource.tags.all()
                ],
                "publishers": [
                    publisher.name
                    for publisher in edition.publishers.all()
                ],
                "translators": [
                    translator.name
                    for translator in edition.translators.all()
                ],
                "edition_number": edition.edition_number,
                "printing_number": edition.printing_number,
                "library_edition_number": edition.library_edition_number,
                "language": edition.language,
                "publication_year": edition.publication_year,
                "calendar_type": edition.calendar_type,
                "isbn": edition.isbn,
                "access_policy": edition.access_policy,
                "required_plan_level": edition.required_plan_level,
                "format": file_format,
                "has_cover": bool(edition.cover_image),
            })

        return paginator.get_paginated_response(results)

    def post(self, request):
        """ثبت اثر، ویرایش و فایل اولیه."""

        serializer = ResourceCreateSerializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            serializer.data,
            status=201,
        )


@method_decorator(never_cache, name="dispatch")
class ResourceCoverView(APIView):
    """ارسال تصویر جلد ویرایش مشخص."""

    permission_classes = [IsLibrarianOrSystemAdminOrReadOnly]

    def get(self, request, edition_id):
        """دریافت تصویر جلد در صورت مجاز بودن دسترسی."""

        edition = (
            get_visible_editions(request)
            .filter(pk=edition_id)
            .first()
        )

        # برای جلوگیری از افشای وجود منابع غیرمجاز، پاسخ ۴۰۴ برگردانده می‌شود.
        if edition is None or not edition.cover_image:
            raise Http404("تصویر جلد موردنظر پیدا نشد.")

        try:
            image_file = edition.cover_image.open("rb")

            # نوع محتوای تصویر بر اساس پسوند فایل تعیین می‌شود.
            content_type = (
                mimetypes.guess_type(edition.cover_image.name)[0]
                or "application/octet-stream"
            )

            return FileResponse(
                image_file,
                content_type=content_type,
            )

        except FileNotFoundError as error:
            raise Http404(
                "فایل تصویر جلد در فضای ذخیره‌سازی پیدا نشد."
            ) from error
