import io
import zipfile
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from rest_framework import serializers, status
from rest_framework.test import APIClient

from accounts.models import Role
from resources.models import Resource
from resources.serializers import ResourceCreateSerializer


User = get_user_model()


def create_malicious_epub():
    """ساخت EPUB با مسیر مخرب برای آزمایش جلوگیری از Path Traversal."""

    output = io.BytesIO()

    with zipfile.ZipFile(output, "w") as epub:
        epub.writestr(
            "mimetype",
            b"application/epub+zip",
            compress_type=zipfile.ZIP_STORED,
        )

        epub.writestr(
            "../outside.txt",
            b"malicious content",
        )

    return output.getvalue()


class ResourceSecurityAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("resource-list-create")

        role, _ = Role.objects.get_or_create(
            code="LIBRARIAN",
            defaults={"name": "LIBRARIAN"},
        )

        self.librarian = User.objects.create_user(
            username="security_librarian",
            email="security_librarian@example.com",
            password="TestPassword123!",
            role=role,
        )

        self.client.force_authenticate(user=self.librarian)

    def post_file(self, uploaded_file):
        return self.client.post(
            self.url,
            {
                "title": "Security Test Resource",
                "file": uploaded_file,
            },
            format="multipart",
        )

    # -----------------------------------------
    # 1. Empty file
    # -----------------------------------------

    def test_empty_file_is_rejected(self):
        uploaded_file = SimpleUploadedFile(
            "empty.epub",
            b"",
            content_type="application/epub+zip",
        )

        response = self.post_file(uploaded_file)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(Resource.objects.count(), 0)

    # -----------------------------------------
    # 2. Maximum upload size
    # -----------------------------------------

    def test_file_larger_than_50_mb_is_rejected(self):
        oversized_file = SimpleNamespace(
            name="large.epub",
            size=ResourceCreateSerializer.MAX_FILE_SIZE + 1,
        )

        serializer = ResourceCreateSerializer()

        with self.assertRaises(serializers.ValidationError):
            serializer.validate_file(oversized_file)

    # -----------------------------------------
    # 3. Invalid file extension
    # -----------------------------------------

    def test_unsupported_file_extension_is_rejected(self):
        uploaded_file = SimpleUploadedFile(
            "malicious.exe",
            b"fake executable content",
            content_type="application/octet-stream",
        )

        response = self.post_file(uploaded_file)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(Resource.objects.count(), 0)

    # -----------------------------------------
    # 4. Fake EPUB file
    # -----------------------------------------

    def test_invalid_epub_content_is_rejected(self):
        uploaded_file = SimpleUploadedFile(
            "fake.epub",
            b"this is not a valid epub archive",
            content_type="application/epub+zip",
        )

        response = self.post_file(uploaded_file)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(Resource.objects.count(), 0)

    # -----------------------------------------
    # 5. EPUB Path Traversal
    # -----------------------------------------

    def test_epub_path_traversal_is_rejected(self):
        uploaded_file = SimpleUploadedFile(
            "malicious.epub",
            create_malicious_epub(),
            content_type="application/epub+zip",
        )

        response = self.post_file(uploaded_file)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(Resource.objects.count(), 0)

    # -----------------------------------------
    # 6. Invalid PDF
    # -----------------------------------------

    def test_invalid_pdf_content_is_rejected(self):
        uploaded_file = SimpleUploadedFile(
            "fake.pdf",
            b"this is not a valid PDF document",
            content_type="application/pdf",
        )

        response = self.post_file(uploaded_file)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(Resource.objects.count(), 0)