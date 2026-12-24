import hashlib
import io
import zipfile
from unittest.mock import patch

import tempfile
from pathlib import Path

from django.test import override_settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Role
from resources.models import Edition, FileVersion, Resource
from resources.serializers import ResourceCreateSerializer


User = get_user_model()


def create_epub():
    """ساخت یک فایل EPUB کوچک و معتبر برای تست."""

    output = io.BytesIO()

    container_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"
               version="1.0">
        <rootfiles>
            <rootfile full-path="OEBPS/content.opf"
                      media-type="application/oebps-package+xml"/>
        </rootfiles>
    </container>
    """

    opf_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <package xmlns="http://www.idpf.org/2007/opf"
             version="3.0">
        <manifest>
            <item id="chapter1"
                  href="chapter1.xhtml"
                  media-type="application/xhtml+xml"/>
        </manifest>
        <spine>
            <itemref idref="chapter1"/>
        </spine>
    </package>
    """

    chapter_xhtml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <html xmlns="http://www.w3.org/1999/xhtml">
        <head><title>Test</title></head>
        <body>
            <h1>Test Book</h1>
            <p>This is a sample chapter.</p>
        </body>
    </html>
    """

    with zipfile.ZipFile(output, "w") as epub:
        epub.writestr(
            "mimetype",
            b"application/epub+zip",
            compress_type=zipfile.ZIP_STORED,
        )
        epub.writestr("META-INF/container.xml", container_xml)
        epub.writestr("OEBPS/content.opf", opf_xml)
        epub.writestr("OEBPS/chapter1.xhtml", chapter_xhtml)

    return output.getvalue()


class ResourceCreateAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("resource-list-create")

        self.librarian = self.create_user("LIBRARIAN")
        self.system_admin = self.create_user("SYSTEM_ADMIN")
        self.normal_user = self.create_user("NORMAL_USER")

    def create_user(self, role_code):
        role, _ = Role.objects.get_or_create(
            code=role_code,
            defaults={"name": role_code},
        )

        return User.objects.create_user(
            username=f"user_{role_code.lower()}",
            email=f"{role_code.lower()}@example.com",
            password="TestPassword123!",
            role=role,
        )

    def post_as(self, user, data):
        self.client.force_authenticate(user=user)

        return self.client.post(
            self.url,
            data,
            format="multipart",
        )

    # --------------------------------------------------
    # 1. Permission tests
    # --------------------------------------------------

    def test_guest_cannot_create_resource(self):
        response = self.client.post(
            self.url,
            {"title": "Test Resource"},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(Resource.objects.count(), 0)

    def test_normal_user_cannot_create_resource(self):
        response = self.post_as(
            self.normal_user,
            {"title": "Test Resource"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(Resource.objects.count(), 0)

    def test_librarian_can_create_resource(self):
        response = self.post_as(
            self.librarian,
            {"title": "Librarian Resource"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(Resource.objects.count(), 1)

    def test_system_admin_can_create_resource(self):
        response = self.post_as(
            self.system_admin,
            {"title": "Admin Resource"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(Resource.objects.count(), 1)

    # --------------------------------------------------
    # 2. Successful file upload
    # --------------------------------------------------

    def test_librarian_can_create_resource_with_valid_epub(self):
        epub_content = create_epub()

        uploaded_file = SimpleUploadedFile(
            "book.epub",
            epub_content,
            content_type="application/epub+zip",
        )

        file_storage = FileVersion._meta.get_field("file").storage

        with (
            patch.object(
                ResourceCreateSerializer,
                "_extract_epub_text",
                return_value="Sample extracted text",
            ),
            patch.object(
                file_storage,
                "save",
                return_value="resource_files/test-book.epub",
            ) as storage_save,
        ):
            response = self.post_as(
                self.librarian,
                {
                    "title": "EPUB Test Book",
                    "file": uploaded_file,
                },
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(Resource.objects.count(), 1)
        self.assertEqual(Edition.objects.count(), 1)
        self.assertEqual(FileVersion.objects.count(), 1)

        file_version = FileVersion.objects.get()
        edition = Edition.objects.get()

        self.assertEqual(file_version.edition_id, edition.pk)
        self.assertEqual(
            file_version.file_hash,
            hashlib.sha256(epub_content).hexdigest(),
        )
        self.assertEqual(
            file_version.extracted_text,
            "Sample extracted text",
        )
        self.assertEqual(
            file_version.processing_status,
            FileVersion.ProcessingStatus.COMPLETED,
        )

        storage_save.assert_called_once()

    # --------------------------------------------------
    # 3. Duplicate SHA256 tests
    # --------------------------------------------------

    def test_duplicate_file_returns_409_even_if_previous_file_is_deleted(self):
        epub_content = create_epub()
        file_hash = hashlib.sha256(epub_content).hexdigest()

        resource = Resource.objects.create(
            title="Previous Resource",
            created_by=self.librarian,
        )

        edition = Edition.objects.create(
            resource=resource,
        )

        FileVersion.objects.create(
            edition=edition,
            file="resource_files/previous-book.epub",
            file_hash=file_hash,
            version_number=1,
            is_current=False,
            is_deleted=True,
            processing_status=FileVersion.ProcessingStatus.COMPLETED,
            created_by=self.librarian,
        )

        uploaded_file = SimpleUploadedFile(
            "another-name.epub",
            epub_content,
            content_type="application/epub+zip",
        )

        response = self.post_as(
            self.librarian,
            {
                "title": "Duplicate Resource",
                "file": uploaded_file,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

        self.assertEqual(Resource.objects.count(), 1)
        self.assertEqual(Edition.objects.count(), 1)
        self.assertEqual(FileVersion.objects.count(), 1)

    # --------------------------------------------------
    # 4. Atomicity tests
    # --------------------------------------------------

    def test_database_rolls_back_if_edition_creation_fails(self):
        initial_resource_count = Resource.objects.count()
        initial_edition_count = Edition.objects.count()

        with patch(
            "resources.serializers.Edition.objects.create",
            side_effect=RuntimeError("Edition creation failed"),
        ):
            client = APIClient(raise_request_exception=False)
            client.force_authenticate(user=self.librarian)

            response = client.post(
                self.url,
                {"title": "Atomicity Test"},
                format="multipart",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

        self.assertEqual(
            Resource.objects.count(),
            initial_resource_count,
        )
        self.assertEqual(
            Edition.objects.count(),
            initial_edition_count,
        )

    def test_stored_file_is_deleted_if_file_version_creation_fails(self):
        epub_content = create_epub()

        uploaded_file = SimpleUploadedFile(
            "atomicity.epub",
            epub_content,
            content_type="application/epub+zip",
        )

        file_storage = FileVersion._meta.get_field("file").storage

        initial_resource_count = Resource.objects.count()
        initial_edition_count = Edition.objects.count()

        with (
            patch.object(
                ResourceCreateSerializer,
                "_extract_epub_text",
                return_value="Sample extracted text",
            ),
            patch.object(
                file_storage,
                "save",
                return_value="resource_files/atomicity.epub",
            ),
            patch.object(file_storage, "delete") as storage_delete,
            patch(
                "resources.serializers.FileVersion.objects.create",
                side_effect=RuntimeError("FileVersion creation failed"),
            ),
        ):
            client = APIClient(raise_request_exception=False)
            client.force_authenticate(user=self.librarian)

            response = client.post(
                self.url,
                {
                    "title": "Atomicity File Test",
                    "file": uploaded_file,
                },
                format="multipart",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

        self.assertEqual(
            Resource.objects.count(),
            initial_resource_count,
        )
        self.assertEqual(
            Edition.objects.count(),
            initial_edition_count,
        )
        self.assertEqual(FileVersion.objects.count(), 0)

        storage_delete.assert_called_once_with(
            "resource_files/atomicity.epub"
        )

    def test_cleanup_failure_returns_500_and_logs_error(self):
        epub_content = create_epub()

        uploaded_file = SimpleUploadedFile(
            "cleanup.epub",
            epub_content,
            content_type="application/epub+zip",
        )

        file_storage = FileVersion._meta.get_field("file").storage

        with (
            patch.object(
                ResourceCreateSerializer,
                "_extract_epub_text",
                return_value="Sample extracted text",
            ),
            patch.object(
                file_storage,
                "save",
                return_value="resource_files/cleanup.epub",
            ),
            patch.object(
                file_storage,
                "delete",
                side_effect=OSError("Storage delete failed"),
            ) as storage_delete,
            patch(
                "resources.serializers.FileVersion.objects.create",
                side_effect=RuntimeError("FileVersion creation failed"),
            ),
            patch(
                "resources.serializers.logger.exception"
            ) as logger_exception,
        ):
            client = APIClient(raise_request_exception=False)
            client.force_authenticate(user=self.librarian)

            response = client.post(
                self.url,
                {
                    "title": "Cleanup Failure Test",
                    "file": uploaded_file,
                },
                format="multipart",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

        storage_delete.assert_called_once()
        logger_exception.assert_called_once()

        self.assertEqual(Resource.objects.count(), 0)
        self.assertEqual(Edition.objects.count(), 0)
        self.assertEqual(FileVersion.objects.count(), 0)

    def test_real_pdf_upload_and_duplicate_detection(self):
        # ساخت یک PDF واقعی و متنی بدون نیاز به فایل خارجی
        pdf_text = "Real PDF integration test content"

        escaped_text = (
            pdf_text
            .replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
        )

        content_stream = (
            "BT\n"
            "/F1 12 Tf\n"
            "72 720 Td\n"
            f"({escaped_text}) Tj\n"
            "ET\n"
        ).encode("ascii")

        pdf_objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            (
                b"<< /Type /Page /Parent 2 0 R "
                b"/MediaBox [0 0 612 792] "
                b"/Resources << /Font << /F1 4 0 R >> >> "
                b"/Contents 5 0 R >>"
            ),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            (
                b"<< /Length "
                + str(len(content_stream)).encode()
                + b" >>\nstream\n"
                + content_stream
                + b"endstream"
            ),
        ]

        pdf_content = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]

        for index, obj in enumerate(pdf_objects, start=1):
            offsets.append(len(pdf_content))
            pdf_content.extend(f"{index} 0 obj\n".encode())
            pdf_content.extend(obj)
            pdf_content.extend(b"\nendobj\n")

        xref_offset = len(pdf_content)

        pdf_content.extend(
            f"xref\n0 {len(pdf_objects) + 1}\n".encode()
        )
        pdf_content.extend(b"0000000000 65535 f \n")

        for offset in offsets[1:]:
            pdf_content.extend(
                f"{offset:010d} 00000 n \n".encode()
            )

        pdf_content.extend(
            (
                f"trailer\n"
                f"<< /Size {len(pdf_objects) + 1} /Root 1 0 R >>\n"
                f"startxref\n{xref_offset}\n"
                f"%%EOF\n"
            ).encode()
        )

        pdf_content = bytes(pdf_content)
        expected_hash = hashlib.sha256(pdf_content).hexdigest()

        with tempfile.TemporaryDirectory() as storage_root:
            test_storages = {
                "default": {
                    "BACKEND": (
                        "django.core.files.storage.FileSystemStorage"
                    ),
                    "OPTIONS": {
                        "location": storage_root,
                    },
                },
                "staticfiles": {
                    "BACKEND": (
                        "django.contrib.staticfiles.storage.StaticFilesStorage"
                    ),
                },
            }

            with override_settings(STORAGES=test_storages):

                # آپلود اول: پردازش و ذخیره‌سازی واقعی
                uploaded_file = SimpleUploadedFile(
                    "integration-test.pdf",
                    pdf_content,
                    content_type="application/pdf",
                )

                response = self.post_as(
                    self.librarian,
                    {
                        "title": "Real PDF Integration Test",
                        "file": uploaded_file,
                    },
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_201_CREATED,
                    response.data,
                )

                self.assertEqual(Resource.objects.count(), 1)
                self.assertEqual(Edition.objects.count(), 1)
                self.assertEqual(FileVersion.objects.count(), 1)

                file_version = FileVersion.objects.get()

                self.assertEqual(
                    file_version.file_hash,
                    expected_hash,
                )

                self.assertIn(
                    pdf_text,
                    file_version.extracted_text,
                )

                self.assertEqual(
                    file_version.processing_status,
                    FileVersion.ProcessingStatus.COMPLETED,
                )

                self.assertTrue(file_version.is_current)

                self.assertTrue(
                    file_version.file.storage.exists(
                        file_version.file.name
                    )
                )

                stored_path = Path(
                    file_version.file.storage.path(
                        file_version.file.name
                    )
                )

                self.assertTrue(stored_path.is_file())
                self.assertEqual(
                    stored_path.read_bytes(),
                    pdf_content,
                )

                # آپلود دوم: محتوای تکراری باید رد شود
                duplicate_file = SimpleUploadedFile(
                    "integration-test.pdf",
                    pdf_content,
                    content_type="application/pdf",
                )

                duplicate_response = self.post_as(
                    self.librarian,
                    {
                        "title": "Duplicate PDF Test",
                        "file": duplicate_file,
                    },
                )

                self.assertEqual(
                    duplicate_response.status_code,
                    status.HTTP_409_CONFLICT,
                    duplicate_response.data,
                )

                self.assertEqual(Resource.objects.count(), 1)
                self.assertEqual(Edition.objects.count(), 1)
                self.assertEqual(FileVersion.objects.count(), 1)

                self.assertTrue(stored_path.is_file())