
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Role


class Command(BaseCommand):
    help = "Create or update the initial system roles"

    @transaction.atomic
    def handle(self, *args, **options):

        roles = [
            {
                "name": "کاربر عادی",
                "code": "NORMAL_USER",
                "description": "استفاده از امکانات مجاز کتابخانه",
            },
            {
                "name": "کتابدار",
                "code": "LIBRARIAN",
                "description": "مدیریت، ثبت و انتشار منابع کتابخانه",
            },
            {
                "name": "مدیر سیستم",
                "code": "SYSTEM_ADMIN",
                "description": "مدیریت کاربران، دسترسی‌های ویژه، اشتراک‌ها و گزارش‌های سیستم",
            },
        ]

        for role_data in roles:
            role, created = Role.objects.update_or_create(
                code=role_data["code"],
                defaults={
                    "name": role_data["name"],
                    "description": role_data["description"],
                },
            )

            if created:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Created role: {role.code}"
                    )
                )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f"Updated role: {role.code}"
                    )
                )

        self.stdout.write(
            self.style.SUCCESS("All initial roles are ready.")
        )
