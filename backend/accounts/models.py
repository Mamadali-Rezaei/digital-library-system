
from django.contrib.auth.models import (
    AbstractUser,
    UserManager
)
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower, Trim


username_validator = RegexValidator(
    regex=r"""^[A-Za-z0-9@.\-_:\\|/~`'"^=;]+$""",
    message="نام کاربری فقط می‌تواند شامل حروف انگلیسی، اعداد و کاراکترهای مجاز باشد."
)


class Role(models.Model):

    name = models.CharField(
        max_length=50
    )

    code = models.CharField(
        max_length=30
    )

    description = models.TextField(
        blank=True
    )

    class Meta:
        db_table = "Roles"

        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="unique_role_name_ci"
            ),

            models.UniqueConstraint(
                Lower("code"),
                name="unique_role_code_ci"
            ),

            models.CheckConstraint(
                condition=(
                    Q(name=Trim("name")) &
                    ~Q(name="")
                ),
                name="role_name_not_blank"
            ),

            models.CheckConstraint(
                condition=(
                    Q(code=Trim("code")) &
                    ~Q(code="")
                ),
                name="role_code_not_blank"
            )
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        self.code = self.code.strip().upper()

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) |
                {"name", "code"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class CustomUserManager(UserManager):

    def create_superuser(
        self,
        username,
        email=None,
        password=None,
        **extra_fields
    ):
        try:
            role = Role.objects.get(code="SYSTEM_ADMIN")
        except Role.DoesNotExist:
            raise ValueError(
                "SYSTEM_ADMIN role must be created before creating a superuser."
            )

        extra_fields["role"] = role

        return super().create_superuser(
            username,
            email,
            password,
            **extra_fields
        )


class User(AbstractUser):

    username = models.CharField(
        max_length=150,
        unique=True,
        validators=[username_validator]
    )

    email = models.EmailField(
        max_length=254
    )

    phone_number = models.CharField(
        max_length=16,
        blank=True,
        null=True
    )

    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="users"
    )

    date_joined = models.DateTimeField(
        db_column="created_at",
        auto_now_add=True
    )

    concurrency_version = models.PositiveIntegerField(
        default=1
    )

    objects = CustomUserManager()

    class Meta:
        db_table = "Users"

        constraints = [
            models.UniqueConstraint(
                Lower("username"),
                name="unique_username_ci"
            ),

            models.UniqueConstraint(
                Lower("email"),
                name="unique_email_ci"
            ),

            models.CheckConstraint(
                condition=(
                    Q(username=Trim("username")) &
                    ~Q(username="")
                ),
                name="user_username_not_blank"
            ),

            models.CheckConstraint(
                condition=(
                    Q(email=Trim("email")) &
                    ~Q(email="")
                ),
                name="user_email_not_blank"
            ),

            models.CheckConstraint(
                condition=(
                    Q(is_superuser=False) |
                    Q(is_staff=True)
                ),
                name="superuser_must_be_staff"
            )
        ]

    def save(self, *args, **kwargs):
        self.username = self.username.strip().lower()
        self.email = self.email.strip().lower()

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) |
                {"username", "email"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.username
