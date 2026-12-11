
from unittest.mock import patch

from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.cache import cache

from rest_framework import status
from rest_framework.test import APITestCase

from rest_framework_simplejwt.tokens import RefreshToken

from .models import Role

from datetime import timedelta


User = get_user_model()


# =====================================================
# Registration Tests
# =====================================================

class RegisterAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):
        cls.normal_role = Role.objects.create(
            name="Normal User",
            code="NORMAL_USER",
        )

        cls.librarian_role = Role.objects.create(
            name="Librarian",
            code="LIBRARIAN",
        )

    def setUp(self):
        cache.clear()

        self.url = reverse("register")

        self.valid_data = {
            "first_name": "محمد رضا",
            "last_name": "احمدی",
            "username": "mohammad_test",
            "email": "mohammad@example.com",
            "phone_country": "IR",
            "phone_number": "09123456789",
            "password": "R8!qT4#zM2@p",
            "password_confirm": "R8!qT4#zM2@p",
        }

        throttle_patcher = patch(
            "accounts.views.RegisterView.throttle_classes",
            [],
        )
        throttle_patcher.start()
        self.addCleanup(throttle_patcher.stop)

    def register(self, data=None):
        return self.client.post(
            self.url,
            data if data is not None else self.valid_data,
            format="json",
        )

    # Successful registration

    def test_register_successfully(self):
        response = self.register()

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(User.objects.count(), 1)

        user = User.objects.get(username="mohammad_test")

        self.assertEqual(user.first_name, "محمد رضا")
        self.assertEqual(user.last_name, "احمدی")
        self.assertEqual(user.email, "mohammad@example.com")
        self.assertEqual(user.phone_number, "+989123456789")
        self.assertEqual(user.role.code, "NORMAL_USER")

        self.assertTrue(user.check_password("R8!qT4#zM2@p"))

        self.assertEqual(
            response.data["message"],
            "ثبت‌نام با موفقیت انجام شد.",
        )

    def test_password_is_not_stored_as_plain_text(self):
        self.register()

        user = User.objects.get(username="mohammad_test")

        self.assertNotEqual(
            user.password,
            "R8!qT4#zM2@p",
        )

    def test_registration_without_phone_is_successful(self):
        data = self.valid_data.copy()
        data.pop("phone_country")
        data.pop("phone_number")

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        user = User.objects.get(username="mohammad_test")
        self.assertFalse(user.phone_number)

    # Required fields

    def test_registration_fails_when_required_field_is_missing(self):
        required_fields = [
            "first_name",
            "last_name",
            "username",
            "email",
            "password",
            "password_confirm",
        ]

        for field in required_fields:
            with self.subTest(field=field):
                data = self.valid_data.copy()
                data.pop(field)

                response = self.register(data)

                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

    def test_phone_country_and_number_must_be_provided_together(self):
        data = self.valid_data.copy()
        data.pop("phone_number")

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # Name validation

    def test_first_name_rejects_numbers(self):
        data = self.valid_data.copy()
        data["first_name"] = "محمد123"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("first_name", response.data)

    def test_last_name_rejects_symbols(self):
        data = self.valid_data.copy()
        data["last_name"] = "احمدی@"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("last_name", response.data)

    # Username validation

    def test_username_is_saved_in_lowercase(self):
        data = self.valid_data.copy()
        data["username"] = "Mohammad_Test"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            User.objects.filter(username="mohammad_test").exists()
        )

    def test_username_rejects_invalid_characters(self):
        data = self.valid_data.copy()
        data["username"] = "محمد رضا"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("username", response.data)

    def test_duplicate_username_is_rejected_case_insensitively(self):
        self.register()

        data = self.valid_data.copy()
        data["username"] = "MOHAMMAD_TEST"
        data["email"] = "another@example.com"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("username", response.data)

    # Email validation

    def test_email_is_saved_in_lowercase(self):
        data = self.valid_data.copy()
        data["email"] = "MOHAMMAD@EXAMPLE.COM"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            User.objects.filter(email="mohammad@example.com").exists()
        )

    def test_invalid_email_is_rejected(self):
        data = self.valid_data.copy()
        data["email"] = "invalid-email"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("email", response.data)

    def test_duplicate_email_is_rejected_case_insensitively(self):
        self.register()

        data = self.valid_data.copy()
        data["username"] = "another_user"
        data["email"] = "MOHAMMAD@EXAMPLE.COM"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("email", response.data)

    # Phone validation

    def test_invalid_country_code_is_rejected(self):
        data = self.valid_data.copy()
        data["phone_country"] = "XX"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("phone_country", response.data)

    def test_phone_rejects_non_english_digits(self):
        data = self.valid_data.copy()
        data["phone_number"] = "۰۹۱۲۳۴۵۶۷۸۹"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("phone_number", response.data)

    def test_invalid_phone_number_is_rejected(self):
        data = self.valid_data.copy()
        data["phone_number"] = "12345"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("phone_number", response.data)

    # Password validation

    def test_password_confirmation_must_match(self):
        data = self.valid_data.copy()
        data["password_confirm"] = "DifferentPassword123!"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("password_confirm", response.data)

    def test_weak_password_is_rejected(self):
        data = self.valid_data.copy()
        data["password"] = "12345678"
        data["password_confirm"] = "12345678"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("password", response.data)

    # User role

    def test_new_user_cannot_choose_privileged_role(self):
        data = self.valid_data.copy()
        data["role"] = self.librarian_role.id

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        user = User.objects.get(username="mohammad_test")

        self.assertEqual(user.role.code, "NORMAL_USER")

    # Duplicate phone numbers

    def test_duplicate_phone_number_is_allowed(self):
        self.register()

        data = self.valid_data.copy()
        data["username"] = "another_user"
        data["email"] = "another@example.com"

        response = self.register(data)

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            User.objects.filter(
                phone_number="+989123456789"
            ).count(),
            2,
        )


# =====================================================
# Login Tests
# =====================================================

class LoginAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):
        cls.normal_role = Role.objects.create(
            name="Normal User",
            code="NORMAL_USER",
        )

        cls.user = User.objects.create_user(
            username="login_test",
            email="login@example.com",
            password="R8!qT4#zM2@p",
            first_name="محمد",
            last_name="رضایی",
            role=cls.normal_role,
        )

    def setUp(self):
        self.url = reverse("login")
        cache.clear()

    def login(self, identifier="login_test", password="R8!qT4#zM2@p"):
        return self.client.post(
            self.url,
            {
                "identifier": identifier,
                "password": password,
            },
            format="json",
        )

    def test_login_with_username_successfully(self):
        response = self.login(identifier="login_test")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertIn("access", response.data["tokens"])
        self.assertIn("refresh", response.data["tokens"])

    def test_login_with_email_successfully(self):
        response = self.login(identifier="login@example.com")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertIn("access", response.data["tokens"])
        self.assertIn("refresh", response.data["tokens"])

    def test_login_with_email_is_case_insensitive(self):
        response = self.login(identifier="LOGIN@EXAMPLE.COM")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_login_with_wrong_password_fails(self):
        response = self.login(password="WrongPassword123!")

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_login_with_unknown_identifier_fails(self):
        response = self.login(identifier="unknown_user")

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.login()

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


# =====================================================
# Token Refresh Tests
# =====================================================

class TokenRefreshAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):
        cls.normal_role = Role.objects.create(
            name="Normal User",
            code="NORMAL_USER",
        )

        cls.user = User.objects.create_user(
            username="refresh_test",
            email="refresh@example.com",
            password="R8!qT4#zM2@p",
            first_name="محمد",
            last_name="رضایی",
            role=cls.normal_role,
        )

    def setUp(self):
        self.url = reverse("token_refresh")
        self.refresh = RefreshToken.for_user(self.user)

    def test_refresh_token_returns_new_tokens(self):
        response = self.client.post(
            self.url,
            {"refresh": str(self.refresh)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_old_refresh_token_is_blacklisted_after_rotation(self):
        old_refresh = str(self.refresh)

        response = self.client.post(
            self.url,
            {"refresh": old_refresh},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        second_response = self.client.post(
            self.url,
            {"refresh": old_refresh},
            format="json",
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


# =====================================================
# Logout Tests
# =====================================================

class LogoutAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):
        cls.normal_role = Role.objects.create(
            name="Normal User",
            code="NORMAL_USER",
        )

        cls.user = User.objects.create_user(
            username="logout_test",
            email="logout@example.com",
            password="R8!qT4#zM2@p",
            first_name="محمد",
            last_name="رضایی",
            role=cls.normal_role,
        )

    def setUp(self):
        cache.clear()

        self.url = reverse("logout")

        self.refresh = RefreshToken.for_user(self.user)
        self.access = str(self.refresh.access_token)
        self.refresh_string = str(self.refresh)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {self.access}"
        )

    def logout(self, refresh=None):
        return self.client.post(
            self.url,
            {
                "refresh": refresh or self.refresh_string,
            },
            format="json",
        )

    def test_logout_successfully(self):
        response = self.logout()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_logout_invalidates_access_token(self):
        response = self.logout()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        second_response = self.logout()

        self.assertEqual(
            second_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_logout_invalidates_refresh_token(self):
        response = self.logout()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        refresh_response = self.client.post(
            reverse("token_refresh"),
            {"refresh": self.refresh_string},
            format="json",
        )

        self.assertEqual(
            refresh_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_logout_rejects_missing_refresh_token(self):
        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_logout_rejects_expired_refresh_token(self):
        expired_refresh = RefreshToken.for_user(self.user)

        expired_refresh.set_exp(
            lifetime=timedelta(seconds=-1)
        )

        response = self.logout(
            refresh=str(expired_refresh)
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_logout_rejects_invalid_refresh_token(self):
        response = self.logout(
            refresh="invalid.refresh.token"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )


    def test_logout_rejects_already_blacklisted_refresh_token_with_new_access(self):
        # First logout: both tokens are invalidated.
        first_response = self.logout()

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK,
        )

        # Create a new valid Access Token for the same user.
        new_refresh = RefreshToken.for_user(self.user)
        new_access = str(new_refresh.access_token)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {new_access}"
        )

        # Try to logout again using the previously blacklisted Refresh Token.
        second_response = self.logout(
            refresh=self.refresh_string
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )