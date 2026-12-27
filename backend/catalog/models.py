from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower, Trim


class Author(models.Model):
    """اطلاعات نویسنده‌ای که می‌تواند به چند منبع کتابخانه متصل باشد."""

    name = models.CharField(
        max_length=255
    )

    class Meta:
        db_table = "Authors"

        constraints = [
            # نام نویسنده نباید خالی یا دارای فاصله اضافی باشد.
            models.CheckConstraint(
                condition=(
                    Q(name=Trim("name")) &
                    ~Q(name="")
                ),
                name="author_name_not_blank"
            )
        ]

    def save(self, *args, **kwargs):
        # حذف فاصله‌های ابتدا و انتهای نام پیش از ذخیره.
        self.name = self.name.strip()

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) | {"name"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Publisher(models.Model):
    """اطلاعات ناشر؛ ارتباط آن با هر ویرایش از طریق EditionPublisher است."""

    name = models.CharField(
        max_length=255
    )

    class Meta:
        db_table = "Publishers"

        constraints = [
            # نام ناشر باید مقدار واقعی و بدون فاصله اضافی باشد.
            models.CheckConstraint(
                condition=(
                    Q(name=Trim("name")) &
                    ~Q(name="")
                ),
                name="publisher_name_not_blank"
            )
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip()

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) | {"name"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Category(models.Model):
    """دسته‌بندی سلسله‌مراتبی منابع."""

    name = models.CharField(
        max_length=255
    )

    parent_category = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="subcategories"
    )

    class Meta:
        db_table = "Categories"

        constraints = [
            # نام دسته‌بندی نباید خالی یا دارای فاصله اضافی باشد.
            models.CheckConstraint(
                condition=(
                    Q(name=Trim("name")) &
                    ~Q(name="")
                ),
                name="category_name_not_blank"
            ),

            # جلوگیری از انتخاب خود دسته‌بندی به‌عنوان والد مستقیم.
            models.CheckConstraint(
                condition=~Q(pk=F("parent_category")),
                name="category_cannot_be_own_parent"
            ),

            # نام دسته‌بندی‌های ریشه بدون حساسیت به بزرگی حروف یکتا است.
            models.UniqueConstraint(
                Lower("name"),
                condition=Q(parent_category__isnull=True),
                name="unique_root_category_name_ci"
            ),

            # نام زیرمجموعه‌ها در میان فرزندان یک والد یکتا است.
            models.UniqueConstraint(
                F("parent_category"),
                Lower("name"),
                condition=Q(parent_category__isnull=False),
                name="unique_sibling_category_name_ci"
            )
        ]

    def clean(self):
        super().clean()

        if not self.parent_category_id or not self.pk:
            return

        # بررسی زنجیره والدها برای جلوگیری از ایجاد چرخه در دسته‌بندی‌ها.
        parent = self.parent_category

        while parent is not None:
            if parent.pk == self.pk:
                raise ValidationError({
                    "parent_category": (
                        "A category cannot be its own ancestor."
                    )
                })

            parent = parent.parent_category

    def save(self, *args, **kwargs):
        self.name = self.name.strip()

        # اعتبارسنجی ساختار والدها پیش از ذخیره.
        self.clean()

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) |
                {"name"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Tag(models.Model):
    """برچسب آزاد برای توصیف و جست‌وجوی بهتر منابع."""

    name = models.CharField(
        max_length=100
    )

    class Meta:
        db_table = "Tags"

        constraints = [
            # جلوگیری از ثبت برچسب خالی یا دارای فاصله اضافی.
            models.CheckConstraint(
                condition=(
                    Q(name=Trim("name")) &
                    ~Q(name="")
                ),
                name="tag_name_not_blank"
            ),

            # نام برچسب در کل سامانه بدون حساسیت به بزرگی حروف یکتا است.
            models.UniqueConstraint(
                Lower("name"),
                name="unique_tag_name_ci"
            )
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip()

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) |
                {"name"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name