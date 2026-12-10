
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import F, Q, Max
from django.db.models.functions import Trim


class CalendarType(models.TextChoices):
    JALALI = "JALALI", "Jalali"
    GREGORIAN = "GREGORIAN", "Gregorian"


class Resource(models.Model):

    class ResourceType(models.TextChoices):
        BOOK = "BOOK", "Book"
        ARTICLE = "ARTICLE", "Article"
        THESIS = "THESIS", "Thesis"
        JOURNAL = "JOURNAL", "Journal"
        OTHER = "OTHER", "Other"

    class PublicationStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    class AccessPolicy(models.TextChoices):
        PUBLIC = "PUBLIC", "Public"
        REGISTERED = "REGISTERED", "Registered Users"
        SUBSCRIPTION = "SUBSCRIPTION", "Subscription"
        CONFIDENTIAL = "CONFIDENTIAL", "Confidential"

    title = models.CharField(max_length=255)

    description = models.TextField(
        blank=True
    )

    resource_type = models.CharField(
        max_length=20,
        choices=ResourceType.choices,
        default=ResourceType.BOOK
    )

    authors = models.ManyToManyField(
        "catalog.Author",
        through="ResourceAuthor",
        related_name="resources"
    )

    categories = models.ManyToManyField(
        "catalog.Category",
        related_name="resources"
    )

    tags = models.ManyToManyField(
        "catalog.Tag",
        related_name="resources",
        blank=True
    )

    language = models.CharField(
        max_length=50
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

    publication_status = models.CharField(
        max_length=20,
        choices=PublicationStatus.choices,
        default=PublicationStatus.DRAFT
    )

    access_policy = models.CharField(
        max_length=20,
        choices=AccessPolicy.choices,
        default=AccessPolicy.PUBLIC
    )

    required_plan_level = models.PositiveSmallIntegerField(
        null=True,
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

    concurrency_version = models.PositiveIntegerField(
        default=1
    )

    is_deleted = models.BooleanField(
        default=False
    )

    class Meta:
        db_table = "Resources"

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(title=Trim("title")) &
                    ~Q(title="")
                ),
                name="resource_title_not_blank"
            ),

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

            models.CheckConstraint(
                condition=Q(
                    publication_status__in=[
                        "DRAFT",
                        "PUBLISHED",
                        "ARCHIVED"
                    ]
                ),
                name="resource_publication_status_valid"
            ),

            models.CheckConstraint(
                condition=Q(
                    access_policy__in=[
                        "PUBLIC",
                        "REGISTERED",
                        "SUBSCRIPTION",
                        "CONFIDENTIAL"
                    ]
                ),
                name="resource_access_policy_valid"
            ),

            models.CheckConstraint(
                condition=(
                    Q(
                        access_policy="SUBSCRIPTION",
                        required_plan_level__in=[1, 2]
                    ) |
                    (
                        ~Q(access_policy="SUBSCRIPTION") &
                        Q(required_plan_level__isnull=True)
                    )
                ),
                name="resource_required_plan_level_valid"
            ),

            models.CheckConstraint(
                condition=(
                    Q(language=Trim("language")) &
                    ~Q(language="")
                ),
                name="resource_language_not_blank"
            ),

            models.CheckConstraint(
                condition=(
                    Q(
                        publication_year__isnull=True,
                        calendar_type__isnull=True
                    ) |
                    Q(
                        publication_year__isnull=False,
                        calendar_type__in=["JALALI", "GREGORIAN"]
                    )
                ),
                name="resource_year_calendar_consistent"
            ),

            models.CheckConstraint(
                condition=Q(concurrency_version__gte=1),
                name="resource_concurrency_version_positive"
            ),
        ]

    def save(self, *args, **kwargs):
        self.title = self.title.strip()
        self.language = self.language.strip()

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) |
                {"title", "language"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class ResourceAuthor(models.Model):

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
            models.UniqueConstraint(
                fields=["resource", "author"],
                name="unique_resource_author"
            ),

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

    class PublicationStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    resource = models.ForeignKey(
        Resource,
        on_delete=models.CASCADE,
        related_name="editions"
    )

    # شماره ویرایش واقعی که از اطلاعات منبع دریافت می‌شود.
    # در صورت نامشخص بودن، خالی می‌ماند.
    edition_number = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    # شماره چاپ واقعی که از اطلاعات منبع دریافت می‌شود.
    # در صورت نامشخص بودن، خالی می‌ماند.
    printing_number = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    # شماره داخلی کتابخانه؛ به‌صورت خودکار و مستقل
    # برای هر Resource از عدد 1 شروع می‌شود.
    library_edition_number = models.PositiveIntegerField(
        editable=False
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

    isbn = models.CharField(
        max_length=20,
        null=True,
        blank=True
    )

    cover_image = models.ImageField(
        upload_to="resource_covers/",
        null=True,
        blank=True
    )

    description = models.TextField(
        blank=True
    )

    publishers = models.ManyToManyField(
        "catalog.Publisher",
        through="EditionPublisher",
        related_name="editions"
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
            models.UniqueConstraint(
                fields=["resource", "library_edition_number"],
                name="unique_resource_library_edition_number"
            ),

            models.UniqueConstraint(
                fields=[
                    "resource",
                    "edition_number",
                    "printing_number"
                ],
                name="unique_resource_edition_printing"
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

            models.CheckConstraint(
                condition=(
                    Q(
                        publication_year__isnull=True,
                        calendar_type__isnull=True
                    ) |
                    Q(
                        publication_year__isnull=False,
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
        ]

    def save(self, *args, **kwargs):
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
            models.UniqueConstraint(
                fields=["edition", "publisher"],
                name="unique_edition_publisher"
            ),
        ]

    def __str__(self):
        return f"{self.edition} - {self.publisher}"


class FileVersion(models.Model):

    class ProcessingStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    resource = models.ForeignKey(
        Resource,
        on_delete=models.CASCADE,
        related_name="file_versions"
    )

    file = models.FileField(
        upload_to="resource_files/"
    )

    file_hash = models.CharField(
        max_length=64,
        unique=True
    )

    version_number = models.PositiveIntegerField()

    is_current = models.BooleanField(
        default=False
    )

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

    is_deleted = models.BooleanField(
        default=False
    )

    class Meta:
        db_table = "FileVersions"

        constraints = [
            models.UniqueConstraint(
                fields=["resource", "version_number"],
                name="unique_resource_file_version"
            ),

            models.UniqueConstraint(
                fields=["resource"],
                condition=Q(
                    is_current=True,
                    is_deleted=False
                ),
                name="one_current_file_per_resource"
            ),

            models.CheckConstraint(
                condition=Q(version_number__gt=0),
                name="file_version_number_positive"
            ),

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

            models.CheckConstraint(
                condition=(
                    Q(is_deleted=False) |
                    Q(is_current=False)
                ),
                name="deleted_file_cannot_be_current"
            ),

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
        self.file_hash = self.file_hash.lower()

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) |
                {"file_hash"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.resource} - "
            f"File Version {self.version_number}"
        )
