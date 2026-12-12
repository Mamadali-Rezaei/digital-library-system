
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower, Trim


class Author(models.Model):

    name = models.CharField(
        max_length=255
    )

    class Meta:
        db_table = "Authors"

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(name=Trim("name")) &
                    ~Q(name="")
                ),
                name="author_name_not_blank"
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


class Publisher(models.Model):

    name = models.CharField(
        max_length=255
    )

    class Meta:
        db_table = "Publishers"

        constraints = [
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
            models.CheckConstraint(
                condition=(
                    Q(name=Trim("name")) &
                    ~Q(name="")
                ),
                name="category_name_not_blank"
            ),
            models.CheckConstraint(
                condition=~Q(pk=F("parent_category")),
                name="category_cannot_be_own_parent"
            ),
            models.UniqueConstraint(
                Lower("name"),
                condition=Q(parent_category__isnull=True),
                name="unique_root_category_name_ci"
            ),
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

    name = models.CharField(
        max_length=100
    )

    class Meta:
        db_table = "Tags"

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(name=Trim("name")) &
                    ~Q(name="")
                ),
                name="tag_name_not_blank"
            ),
            models.UniqueConstraint(
                Lower("name"),
                name="unique_tag_name_ci"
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
