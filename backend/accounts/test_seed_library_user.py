import secrets
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command, get_commands
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from .models import Role, User


@override_settings(DEBUG=True)
class SeedLibraryUserTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_roles", stdout=StringIO())

    def seed(self, name):
        call_command("seed_library_user", name, stdout=StringIO())

    def test_command_is_registered(self):
        self.assertIn("seed_library_user", get_commands())

    def test_creates_both_supported_roles(self):
        for name, role_code in (
            ("librarian", "LIBRARIAN"),
            ("manager", "SYSTEM_ADMIN"),
        ):
            password = secrets.token_urlsafe(32)

            with patch("getpass.getpass", side_effect=[password, password]):
                self.seed(name)

            user = User.objects.get(username=name)

            self.assertEqual(user.role.code, role_code)
            self.assertEqual(user.email, f"{name}@example.invalid")
            self.assertEqual(user.first_name, user.role.name)
            self.assertEqual(user.is_staff, name == "manager")
            self.assertFalse(user.is_superuser)
            self.assertTrue(user.is_active)
            self.assertTrue(user.check_password(password))

    def test_second_run_does_not_change_existing_password(self):
        password = secrets.token_urlsafe(32)

        with patch("getpass.getpass", side_effect=[password, password]):
            self.seed("librarian")

        user = User.objects.get(username="librarian")
        original_password_hash = user.password

        # اجرای دوباره نباید رمز جدید بخواهد یا رمز قبلی را تغییر دهد.
        with patch("getpass.getpass") as password_prompt:
            self.seed("librarian")

        user.refresh_from_db()

        self.assertEqual(user.password, original_password_hash)
        password_prompt.assert_not_called()

    def test_does_not_promote_or_overwrite_existing_user(self):
        user = User.objects.create_user(
            username="manager",
            email="other@example.org",
            role=Role.objects.get(code="NORMAL_USER"),
        )

        with self.assertRaises(CommandError):
            self.seed("manager")

        user.refresh_from_db()

        self.assertEqual(user.role.code, "NORMAL_USER")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_rejects_password_mismatch(self):
        with patch(
            "getpass.getpass",
            side_effect=["First-password-123!", "Second-password-456!"],
        ):
            with self.assertRaisesMessage(CommandError, "Passwords do not match"):
                self.seed("librarian")

        self.assertFalse(User.objects.filter(username="librarian").exists())

    @override_settings(DEBUG=False)
    def test_command_is_disabled_outside_development(self):
        with self.assertRaisesMessage(CommandError, "development"):
            self.seed("manager")

        self.assertFalse(User.objects.filter(username="manager").exists())