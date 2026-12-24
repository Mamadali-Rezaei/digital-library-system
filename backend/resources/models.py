from django.conf import settings
from django.db import models, transaction
from django.db.models import Q, Max


class CalendarType(models.TextChoices):
    """نوع تقویم مورد استفاده برای ثبت سال انتشار."""

    JALALI = "JALALI", "Jalali"
    GREGORIAN = "GREGORIAN", "Gregorian"


class Resource(models.Model):
    """هویت مفهومی اثر، مستقل از چاپ‌ها و فایل‌های هر ویرایش."""

    class ResourceType(models.TextChoices):
        BOOK = "BOOK", "Book"
        ARTICLE = "ARTICLE", "Article"
        THESIS = "THESIS", "Thesis"
        JOURNAL = "JOURNAL", "Journal"
        OTHER = "OTHER", "Other"

    # عنوان برای ذخیره پیش‌نویس ناقص اختیاری است.
    title = models.CharField(
        max_length=255,
        blank=True
    )

    description = models.TextField(
        blank=True
    )

    resource_type = models.CharField(
        max_length=20,
        choices=ResourceType.choices,
        default=ResourceType.BOOK
    )

    # نویسندگان به خود اثر تعلق دارند، نه به یک ویرایش مشخص.
    authors = models.ManyToManyField(
        "catalog.Author",
        through="ResourceAuthor",
        related_name="resources"
    )

    # دسته‌بندی و برچسب نیز ویژگی‌های کلی اثر هستند.
    categories = models.ManyToManyField(
        "catalog.Category",
        related_name="resources",
        blank=True
    )

    tags = models.ManyToManyField(
        "catalog.Tag",
        related_name="resources",
        blank=True
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_resources"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    # فقط برای تشخیص تعارض ویرایش هم‌زمان است؛ ربطی به نسخه فایل ندارد.
    concurrency_version = models.PositiveIntegerField(
        default=1
    )

    # حذف نرم برای حفظ سوابق در پایگاه داده.
    is_deleted = models.BooleanField(
        default=False
    )

    class Meta:
        db_table = "Resources"

        constraints = [
            # محدود کردن نوع منبع به مقادیر تعریف‌شده در ResourceType.
            models.CheckConstraint(
                condition=Q(
                    resource_type__in=[
                        "BOOK",
                        "ARTICLE",
                        "THESIS",
                        "JOURNAL",
                        "OTHER"
                    ]
                ),
                name="resource_type_valid"
            ),

            # مقدار نسخه ویرایش هم‌زمان نباید کمتر از یک باشد.
            models.CheckConstraint(
                condition=Q(concurrency_version__gte=1),
                name="resource_concurrency_version_positive"
            ),
        ]

    def save(self, *args, **kwargs):
        # حذف فاصله‌های ابتدا و انتهای عنوان.
        self.title = self.title.strip()

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) |
                {"title"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.title or f"Resource {self.pk}"


class ResourceAuthor(models.Model):
    """جدول واسط نویسندگان اثر با حفظ ترتیب نمایش آن‌ها."""

    resource = models.ForeignKey(
        Resource,
        on_delete=models.CASCADE,
        related_name="resource_authors"
    )

    author = models.ForeignKey(
        "catalog.Author",
        on_delete=models.PROTECT,
        related_name="resource_authors"
    )

    author_order = models.PositiveIntegerField()

    class Meta:
        db_table = "ResourceAuthors"

        constraints = [
            # یک نویسنده نباید دوبار به یک اثر متصل شود.
            models.UniqueConstraint(
                fields=["resource", "author"],
                name="unique_resource_author"
            ),

            # هر جایگاه ترتیب در یک اثر فقط به یک نویسنده اختصاص دارد.
            models.UniqueConstraint(
                fields=["resource", "author_order"],
                name="unique_resource_author_order"
            ),

            models.CheckConstraint(
                condition=Q(author_order__gt=0),
                name="resource_author_order_positive"
            ),
        ]

    def __str__(self):
        return f"{self.resource} - {self.author}"


class Edition(models.Model):
    """یک ویرایش یا چاپ مشخص از اثر."""

    class PublicationStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    class AccessPolicy(models.TextChoices):
        PUBLIC = "PUBLIC", "Public"
        REGISTERED = "REGISTERED", "Registered Users"
        SUBSCRIPTION = "SUBSCRIPTION", "Subscription"
        CONFIDENTIAL = "CONFIDENTIAL", "Confidential"

    resource = models.ForeignKey(
        Resource,
        on_delete=models.CASCADE,
        related_name="editions"
    )

    # شماره ویرایش واقعی که توسط ناشر یا پدیدآورنده مشخص می‌شود.
    edition_number = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    # شماره چاپ همان ویرایش؛ تجدید چاپ به‌تنهایی ویرایش جدید نیست.
    printing_number = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    # شماره داخلی کتابخانه برای شناسایی ویرایش‌های یک اثر.
    library_edition_number = models.PositiveIntegerField(
        editable=False
    )

    language = models.CharField(
        max_length=50,
        blank=True,
        default=""
    )

    publication_year = models.PositiveSmallIntegerField(
        null=True,
        blank=True
    )

    calendar_type = models.CharField(
        max_length=10,
        choices=CalendarType.choices,
        null=True,
        blank=True
    )

    # ISBN اختیاری است، اما در صورت ثبت باید در کل سامانه یکتا باشد.
    isbn = models.CharField(
        max_length=20,
        null=True,
        blank=True
    )

    # سیاست دسترسی به فایل کامل این ویرایش را مشخص می‌کند.
    access_policy = models.CharField(
        max_length=20,
        choices=AccessPolicy.choices,
        blank=True,
        default=""
    )

    # فقط برای سیاست اشتراکی مقدار سطح اشتراک دریافت می‌کند.
    required_plan_level = models.PositiveSmallIntegerField(
        null=True,
        blank=True
    )

    cover_image = models.ImageField(
        upload_to="resource_covers/",
        null=True,
        blank=True
    )

    # توضیحات اختصاصی همین ویرایش؛ توضیحات کلی اثر در Resource است.
    description = models.TextField(
        blank=True
    )

    # ناشر و مترجم ممکن است بین ویرایش‌های مختلف یک اثر متفاوت باشند.
    publishers = models.ManyToManyField(
        "catalog.Publisher",
        through="EditionPublisher",
        related_name="editions"
    )

    translators = models.ManyToManyField(
        "catalog.Author",
        through="EditionTranslator",
        related_name="translated_editions",
        blank=True
    )

    publication_status = models.CharField(
        max_length=20,
        choices=PublicationStatus.choices,
        default=PublicationStatus.DRAFT
    )

    is_deleted = models.BooleanField(
        default=False
    )

    class Meta:
        db_table = "Editions"

        constraints = [
            # شماره داخلی هر ویرایش در محدوده یک اثر یکتا است.
            models.UniqueConstraint(
                fields=["resource", "library_edition_number"],
                name="unique_resource_library_edition_number"
            ),

            # ترکیب شماره ویرایش و شماره چاپ برای یک اثر تکراری نیست.
            models.UniqueConstraint(
                fields=[
                    "resource",
                    "edition_number",
                    "printing_number"
                ],
                name="unique_resource_edition_printing"
            ),

            # ISBNهای خالی مشمول یکتایی نیستند.
            models.UniqueConstraint(
                fields=["isbn"],
                condition=(
                    Q(isbn__isnull=False) &
                    ~Q(isbn="")
                ),
                name="unique_edition_isbn"
            ),

            models.CheckConstraint(
                condition=(
                    Q(edition_number__isnull=True) |
                    Q(edition_number__gt=0)
                ),
                name="edition_number_positive"
            ),

            models.CheckConstraint(
                condition=(
                    Q(printing_number__isnull=True) |
                    Q(printing_number__gt=0)
                ),
                name="printing_number_positive"
            ),

            # سال انتشار و نوع تقویم باید با هم ثبت شوند یا هر دو خالی باشند.
            models.CheckConstraint(
                condition=(
                    Q(
                        publication_year__isnull=True,
                        calendar_type__isnull=True
                    ) |
                    Q(
                        publication_year__isnull=False,
                        calendar_type__isnull=False,
                        calendar_type__in=["JALALI", "GREGORIAN"]
                    )
                ),
                name="edition_year_calendar_consistent"
            ),

            models.CheckConstraint(
                condition=Q(
                    publication_status__in=[
                        "DRAFT",
                        "PUBLISHED",
                        "ARCHIVED"
                    ]
                ),
                name="edition_publication_status_valid"
            ),

            models.CheckConstraint(
                condition=Q(
                    access_policy__in=[
                        "",
                        "PUBLIC",
                        "REGISTERED",
                        "SUBSCRIPTION",
                        "CONFIDENTIAL"
                    ]
                ),
                name="edition_access_policy_valid"
            ),

            # سطح اشتراک فقط برای سیاست SUBSCRIPTION و با مقدار ۱ یا ۲ معتبر است.
            models.CheckConstraint(
                condition=(
                    Q(
                        access_policy="SUBSCRIPTION",
                        required_plan_level__in=[1, 2]
                    ) |
                    (
                        Q(
                            access_policy__in=[
                                "",
                                "PUBLIC",
                                "REGISTERED",
                                "CONFIDENTIAL"
                            ]
                        ) &
                        Q(required_plan_level__isnull=True)
                    )
                ),
                name="edition_required_plan_level_valid"
            ),
        ]

    def save(self, *args, **kwargs):
        # پاک‌سازی ورودی‌های متنی پیش از ذخیره.
        self.language = self.language.strip()

        if self.isbn is not None:
            self.isbn = self.isbn.strip() or None

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) |
                {"language", "isbn"}
            )

        # قفل رکورد اثر مانع تخصیص هم‌زمان شماره داخلی تکراری می‌شود.
        if self.pk is None and self.resource_id is not None:
            with transaction.atomic():
                resource = Resource.objects.select_for_update().get(
                    pk=self.resource_id
                )

                last_number = (
                    Edition.objects
                    .filter(resource=resource)
                    .aggregate(
                        max_number=Max("library_edition_number")
                    )["max_number"]
                    or 0
                )

                self.library_edition_number = last_number + 1

                super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.resource} - "
            f"Edition {self.library_edition_number}"
        )


class EditionPublisher(models.Model):
    """جدول واسط ناشرهای مرتبط با هر ویرایش."""

    edition = models.ForeignKey(
        Edition,
        on_delete=models.CASCADE,
        related_name="edition_publishers"
    )

    publisher = models.ForeignKey(
        "catalog.Publisher",
        on_delete=models.PROTECT,
        related_name="edition_publishers"
    )

    class Meta:
        db_table = "EditionPublishers"

        constraints = [
            # ثبت دوباره یک ناشر برای همان ویرایش مجاز نیست.
            models.UniqueConstraint(
                fields=["edition", "publisher"],
                name="unique_edition_publisher"
            ),
        ]

    def __str__(self):
        return f"{self.edition} - {self.publisher}"


class EditionTranslator(models.Model):
    """جدول واسط مترجمان و ترتیب نمایش آن‌ها برای هر ویرایش."""

    edition = models.ForeignKey(
        Edition,
        on_delete=models.CASCADE,
        related_name="edition_translators"
    )

    translator = models.ForeignKey(
        "catalog.Author",
        on_delete=models.PROTECT,
        related_name="edition_translations"
    )

    translator_order = models.PositiveIntegerField()

    class Meta:
        db_table = "EditionTranslators"

        constraints = [
            # یک مترجم نباید برای یک ویرایش دوبار ثبت شود.
            models.UniqueConstraint(
                fields=["edition", "translator"],
                name="unique_edition_translator"
            ),

            # هر جایگاه ترتیب در یک ویرایش فقط به یک مترجم اختصاص دارد.
            models.UniqueConstraint(
                fields=["edition", "translator_order"],
                name="unique_edition_translator_order"
            ),

            models.CheckConstraint(
                condition=Q(translator_order__gt=0),
                name="edition_translator_order_positive"
            ),
        ]

    def __str__(self):
        return f"{self.edition} - {self.translator}"


class FileVersion(models.Model):
    """نسخه فنی فایل متعلق به یک Edition."""

    class ProcessingStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    # هر نسخه فایل به یک ویرایش مشخص تعلق دارد.
    edition = models.ForeignKey(
        Edition,
        on_delete=models.CASCADE,
        related_name="file_versions",
    )

    file = models.FileField(
        upload_to="resource_files/"
    )

    # هش SHA256 برای جلوگیری از ثبت محتوای یکسان در کل سامانه.
    file_hash = models.CharField(
        max_length=64,
        unique=True
    )

    version_number = models.PositiveIntegerField()

    is_current = models.BooleanField(
        default=False
    )

    # وضعیت پردازش فایل و استخراج محتوا را مشخص می‌کند.
    processing_status = models.CharField(
        max_length=20,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.PENDING
    )

    extracted_text = models.TextField(
        blank=True
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_file_versions"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    # حذف نرم برای نگهداری سوابق نسخه‌های قبلی فایل.
    is_deleted = models.BooleanField(
        default=False
    )

    class Meta:
        db_table = "FileVersions"

        constraints = [
            # شماره نسخه در محدوده یک ویرایش یکتا است.
            models.UniqueConstraint(
                fields=["edition", "version_number"],
                name="unique_edition_file_version"
            ),

            # برای هر ویرایش فقط یک نسخه فعال می‌تواند نسخه جاری باشد.
            models.UniqueConstraint(
                fields=["edition"],
                condition=Q(
                    is_current=True,
                    is_deleted=False
                ),
                name="one_current_file_per_edition"
            ),

            models.CheckConstraint(
                condition=Q(version_number__gt=0),
                name="file_version_number_positive"
            ),

            # قالب هش باید دقیقاً ۶۴ رقم هگزادسیمال کوچک باشد.
            models.CheckConstraint(
                condition=Q(file_hash__regex=r"^[0-9a-f]{64}$"),
                name="file_hash_sha256_format"
            ),

            models.CheckConstraint(
                condition=~Q(file=""),
                name="file_version_file_not_empty"
            ),

            models.CheckConstraint(
                condition=Q(
                    processing_status__in=[
                        "PENDING",
                        "PROCESSING",
                        "COMPLETED",
                        "FAILED"
                    ]
                ),
                name="file_processing_status_valid"
            ),

            # نسخه حذف‌شده نباید به‌عنوان نسخه جاری باقی بماند.
            models.CheckConstraint(
                condition=(
                    Q(is_deleted=False) |
                    Q(is_current=False)
                ),
                name="deleted_file_cannot_be_current"
            ),

            # فقط فایل پردازش‌شده و فعال می‌تواند نسخه جاری باشد.
            models.CheckConstraint(
                condition=(
                    Q(is_current=False) |
                    (
                        Q(is_deleted=False) &
                        Q(processing_status="COMPLETED")
                    )
                ),
                name="current_file_must_be_completed"
            ),
        ]

    def save(self, *args, **kwargs):
        # یکسان‌سازی حروف هش برای مقایسه و جلوگیری از ثبت متفاوت یک هش.
        self.file_hash = self.file_hash.lower()

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) |
                {"file_hash"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.edition} - "
            f"File Version {self.version_number}"
        )