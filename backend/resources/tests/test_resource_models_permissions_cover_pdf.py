import base64
import hashlib
import io
import tempfile
from pathlib import Path
from unittest.mock import Mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import (
    TestCase,
    TransactionTestCase,
    override_settings,
)
from django.urls import reverse

from rest_framework import serializers, status
from rest_framework.test import APIClient

from accounts.models import Role
from resources.models import Edition, FileVersion, Resource
from resources.permissions import IsLibrarianOrSystemAdminOrReadOnly
from resources.serializers import (
    ResourceCreateSerializer,
    _extract_pdf_text_worker,
)


User = get_user_model()


class ResourceModelTests(TestCase):

    def setUp(self):
        role, _ = Role.objects.get_or_create(
            code="LIBRARIAN",
            defaults={"name": "LIBRARIAN"},
        )

        self.user = User.objects.create_user(
            username="resource_model_user",
            email="resource_model_user@example.com",
            password="TestPassword123!",
            role=role,
        )

    def make_resource(self, title="  Test title  "):
        return Resource.objects.create(
            title=title,
            created_by=self.user,
        )

    def test_resource_strips_title_on_create(self):
        resource = self.make_resource()

        self.assertEqual(resource.title, "Test title")

    def test_resource_strips_title_when_title_is_updated_with_update_fields(self):
        resource = self.make_resource("Initial")
        resource.title = "  Updated title  "
        resource.description = "Changed description"

        resource.save(update_fields=["description"])
        resource.refresh_from_db()

        self.assertEqual(resource.title, "Updated title")

    def test_resource_string_falls_back_to_id_when_title_is_empty(self):
        resource = self.make_resource("")

        self.assertEqual(
            str(resource),
            f"Resource {resource.pk}",
        )

    def test_concurrency_version_defaults_to_one(self):
        resource = self.make_resource()

        self.assertEqual(resource.concurrency_version, 1)

    def test_edition_library_number_increments_per_resource(self):
        resource = self.make_resource()

        first = Edition.objects.create(resource=resource)
        second = Edition.objects.create(resource=resource)

        other_resource = self.make_resource("Other")
        other = Edition.objects.create(resource=other_resource)

        self.assertEqual(first.library_edition_number, 1)
        self.assertEqual(second.library_edition_number, 2)
        self.assertEqual(other.library_edition_number, 1)

    def test_edition_strips_language_and_normalizes_empty_isbn(self):
        resource = self.make_resource()

        edition = Edition.objects.create(
            resource=resource,
            language="  Persian  ",
            isbn="   ",
        )

        self.assertEqual(edition.language, "Persian")
        self.assertIsNone(edition.isbn)

    def test_edition_strips_isbn(self):
        resource = self.make_resource()

        edition = Edition.objects.create(
            resource=resource,
            isbn="  9781234567890  ",
        )

        self.assertEqual(edition.isbn, "9781234567890")

    def test_duplicate_nonempty_isbn_is_rejected(self):
        resource = self.make_resource()

        Edition.objects.create(
            resource=resource,
            isbn="9781234567890",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Edition.objects.create(
                    resource=resource,
                    isbn="9781234567890",
                )

    def test_empty_isbn_can_be_reused(self):
        resource = self.make_resource()

        Edition.objects.create(
            resource=resource,
            isbn=None,
        )
        Edition.objects.create(
            resource=resource,
            isbn=None,
        )

    def test_year_and_calendar_must_be_consistent(self):
        resource = self.make_resource()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Edition.objects.create(
                    resource=resource,
                    publication_year=1405,
                    calendar_type=None,
                )

    def test_subscription_policy_requires_plan_level_one_or_two(self):
        resource = self.make_resource()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Edition.objects.create(
                    resource=resource,
                    access_policy=Edition.AccessPolicy.SUBSCRIPTION,
                    required_plan_level=3,
                )

    def test_non_subscription_policy_rejects_plan_level(self):
        resource = self.make_resource()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Edition.objects.create(
                    resource=resource,
                    access_policy=Edition.AccessPolicy.PUBLIC,
                    required_plan_level=1,
                )

    def test_file_version_normalizes_hash_to_lowercase(self):
        resource = self.make_resource()
        edition = Edition.objects.create(resource=resource)

        file_version = FileVersion.objects.create(
            edition=edition,
            file="resource_files/test.epub",
            file_hash="A" * 64,
            version_number=1,
            created_by=self.user,
        )

        self.assertEqual(file_version.file_hash, "a" * 64)

    def test_only_one_active_current_file_version_per_edition(self):
        resource = self.make_resource()
        edition = Edition.objects.create(resource=resource)

        FileVersion.objects.create(
            edition=edition,
            file="resource_files/one.epub",
            file_hash=hashlib.sha256(b"one").hexdigest(),
            version_number=1,
            is_current=True,
            processing_status=FileVersion.ProcessingStatus.COMPLETED,
            created_by=self.user,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FileVersion.objects.create(
                    edition=edition,
                    file="resource_files/two.epub",
                    file_hash=hashlib.sha256(b"two").hexdigest(),
                    version_number=2,
                    is_current=True,
                    processing_status=FileVersion.ProcessingStatus.COMPLETED,
                    created_by=self.user,
                )

    def test_deleted_file_version_cannot_be_current(self):
        resource = self.make_resource()
        edition = Edition.objects.create(resource=resource)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FileVersion.objects.create(
                    edition=edition,
                    file="resource_files/deleted.epub",
                    file_hash=hashlib.sha256(b"deleted").hexdigest(),
                    version_number=1,
                    is_current=True,
                    is_deleted=True,
                    processing_status=FileVersion.ProcessingStatus.COMPLETED,
                    created_by=self.user,
                )

    def test_current_file_must_be_completed(self):
        resource = self.make_resource()
        edition = Edition.objects.create(resource=resource)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FileVersion.objects.create(
                    edition=edition,
                    file="resource_files/pending.epub",
                    file_hash=hashlib.sha256(b"pending").hexdigest(),
                    version_number=1,
                    is_current=True,
                    processing_status=FileVersion.ProcessingStatus.PENDING,
                    created_by=self.user,
                )


class ResourcePermissionTests(TestCase):

    def setUp(self):
        self.permission = IsLibrarianOrSystemAdminOrReadOnly()

    def make_request(self, method, user):
        request = Mock()
        request.method = method
        request.user = user
        return request

    def test_safe_methods_are_allowed_for_guest(self):
        from django.contrib.auth.models import AnonymousUser

        for method in ("GET", "HEAD", "OPTIONS"):
            with self.subTest(method=method):
                self.assertTrue(
                    self.permission.has_permission(
                        self.make_request(method, AnonymousUser()),
                        None,
                    )
                )

    def test_guest_cannot_use_post(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertFalse(
            self.permission.has_permission(
                self.make_request("POST", AnonymousUser()),
                None,
            )
        )

    def test_authenticated_user_without_role_cannot_post(self):
        user = Mock(
            is_authenticated=True,
            role=None,
        )

        self.assertFalse(
            self.permission.has_permission(
                self.make_request("POST", user),
                None,
            )
        )

    def test_only_librarian_and_system_admin_can_post(self):
        for role_code in ("LIBRARIAN", "SYSTEM_ADMIN"):
            with self.subTest(role=role_code):
                user = Mock(
                    is_authenticated=True,
                    role=Mock(code=role_code),
                )

                self.assertTrue(
                    self.permission.has_permission(
                        self.make_request("POST", user),
                        None,
                    )
                )

    def test_normal_user_cannot_post(self):
        user = Mock(
            is_authenticated=True,
            role=Mock(code="NORMAL_USER"),
        )

        self.assertFalse(
            self.permission.has_permission(
                self.make_request("POST", user),
                None,
            )
        )


class ResourceCoverAPITests(TransactionTestCase):

    # A tiny valid 1x1 PNG image.
    PNG_BYTES = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j3ioAAAAASUVORK5CYII="
    )

    def setUp(self):
        self.temp_media = tempfile.TemporaryDirectory()
        self.override = override_settings(
            MEDIA_ROOT=self.temp_media.name,
        )
        self.override.enable()

        role, _ = Role.objects.get_or_create(
            code="LIBRARIAN",
            defaults={"name": "LIBRARIAN"},
        )

        self.user = User.objects.create_user(
            username="cover_librarian",
            email="cover_librarian@example.com",
            password="TestPassword123!",
            role=role,
        )

        self.client = APIClient()

        self.resource = Resource.objects.create(
            title="Cover Resource",
            created_by=self.user,
        )

    def tearDown(self):
        self.override.disable()
        self.temp_media.cleanup()

    def create_edition(self, **kwargs):
        defaults = {
            "resource": self.resource,
            "publication_status": Edition.PublicationStatus.PUBLISHED,
            "access_policy": Edition.AccessPolicy.PUBLIC,
        }
        defaults.update(kwargs)

        return Edition.objects.create(**defaults)

    def cover_url(self, edition):
        return reverse("resource-cover", args=[edition.pk])

    def test_public_cover_is_returned_for_guest(self):
        edition = self.create_edition()

        edition.cover_image.save(
            "cover.png",
            SimpleUploadedFile(
                "cover.png",
                self.PNG_BYTES,
                content_type="image/png",
            ),
            save=True,
        )

        response = self.client.get(self.cover_url(edition))

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertIn(
            "no-store",
            response.get("Cache-Control", ""),
        )

        response.close()

    def test_missing_cover_returns_404(self):
        edition = self.create_edition()

        response = self.client.get(self.cover_url(edition))

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unpublished_edition_cover_returns_404(self):
        edition = self.create_edition(
            publication_status=Edition.PublicationStatus.DRAFT,
        )
        edition.cover_image = "resource_covers/not-real.png"
        edition.save()

        response = self.client.get(self.cover_url(edition))

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_registered_only_cover_is_hidden_from_guest(self):
        edition = self.create_edition(
            access_policy=Edition.AccessPolicy.REGISTERED,
        )
        edition.cover_image = "resource_covers/not-real.png"
        edition.save()

        response = self.client.get(self.cover_url(edition))

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_deleted_resource_cover_returns_404(self):
        self.resource.is_deleted = True
        self.resource.save()

        edition = self.create_edition()
        edition.cover_image = "resource_covers/not-real.png"
        edition.save()

        response = self.client.get(self.cover_url(edition))

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_missing_physical_cover_file_returns_404(self):
        edition = self.create_edition()
        edition.cover_image = "resource_covers/missing.png"
        edition.save()

        response = self.client.get(self.cover_url(edition))

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )


class ResourcePDFWorkerTests(TestCase):

    def run_worker(self, pdf_bytes, max_pages=500, max_text_size=1024):
        from multiprocessing import Pipe
        from resources.serializers import PDFExtractionJob

        input_file = tempfile.NamedTemporaryFile(
            suffix=".pdf",
            delete=False,
        )
        output_file = tempfile.NamedTemporaryFile(
            suffix=".txt",
            delete=False,
        )

        input_path = input_file.name
        output_path = output_file.name

        input_file.write(pdf_bytes)
        input_file.close()
        output_file.close()

        parent, child = Pipe(duplex=False)

        try:
            job = PDFExtractionJob(
                input_path=input_path,
                output_path=output_path,
                max_pages=max_pages,
                max_text_size=max_text_size,
            )

            _extract_pdf_text_worker(job, child)

            result = parent.recv()

            text = (
                Path(output_path).read_text(encoding="utf-8")
                if result[0] == "success"
                else None
            )

            return result, text

        finally:
            parent.close()
            child.close()

            Path(input_path).unlink(missing_ok=True)
            Path(output_path).unlink(missing_ok=True)

    def make_pdf(self, encrypted=False, pages=1):
        from pypdf import PdfWriter

        writer = PdfWriter()

        for _ in range(pages):
            writer.add_blank_page(
                width=72,
                height=72,
            )

        if encrypted:
            writer.encrypt("secret")

        output = io.BytesIO()
        writer.write(output)

        return output.getvalue()

    def test_pdf_worker_rejects_encrypted_pdf(self):
        result, _ = self.run_worker(
            self.make_pdf(encrypted=True),
        )

        self.assertEqual(result[0], "error")
        self.assertIn("رمزگذاری", result[1])

    def test_pdf_worker_rejects_pdf_without_pages(self):
        result, _ = self.run_worker(
            self.make_pdf(pages=0),
        )

        self.assertEqual(result[0], "error")
        self.assertIn("فاقد صفحه", result[1])

    def test_pdf_worker_rejects_too_many_pages(self):
        result, _ = self.run_worker(
            self.make_pdf(pages=2),
            max_pages=1,
        )

        self.assertEqual(result[0], "error")
        self.assertIn("تعداد صفحات", result[1])

    def test_pdf_worker_accepts_valid_pdf_and_returns_text_file(self):
        result, text = self.run_worker(
            self.make_pdf(),
        )

        self.assertEqual(result, ("success", None))
        self.assertEqual(text, "")


class ResourceFileValidationUnitTests(TestCase):

    def test_oversized_file_raises_drf_validation_error(self):
        from types import SimpleNamespace

        uploaded_file = SimpleNamespace(
            name="large.epub",
            size=ResourceCreateSerializer.MAX_FILE_SIZE + 1,
        )

        serializer = ResourceCreateSerializer()

        with self.assertRaises(serializers.ValidationError):
            serializer.validate_file(uploaded_file)