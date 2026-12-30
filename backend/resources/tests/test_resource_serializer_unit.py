from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from resources.serializers import (
    EPUBTextParser,
    ResourceCreateSerializer,
)


class EPUBPathNormalizationTests(SimpleTestCase):

    def setUp(self):
        self.serializer = ResourceCreateSerializer()

    def test_normalizes_relative_path(self):
        result = self.serializer._normalize_epub_path(
            "chapter1.xhtml",
            "OEBPS/Text",
        )

        self.assertEqual(
            result,
            "OEBPS/Text/chapter1.xhtml",
        )

    def test_decodes_url_encoded_path(self):
        result = self.serializer._normalize_epub_path(
            "My%20Book.xhtml",
            "OEBPS",
        )

        self.assertEqual(
            result,
            "OEBPS/My Book.xhtml",
        )

    def test_rejects_parent_directory_traversal(self):
        with self.assertRaises(ValueError):
            self.serializer._normalize_epub_path(
                "../../outside.txt",
                "OEBPS",
            )

    def test_rejects_encoded_parent_directory_traversal(self):
        with self.assertRaises(ValueError):
            self.serializer._normalize_epub_path(
                "%2e%2e/%2e%2e/outside.txt",
                "OEBPS",
            )

    def test_rejects_absolute_path(self):
        with self.assertRaises(ValueError):
            self.serializer._normalize_epub_path(
                "/etc/passwd",
            )

    def test_rejects_windows_path(self):
        with self.assertRaises(ValueError):
            self.serializer._normalize_epub_path(
                r"..\outside.txt",
            )

    def test_rejects_null_byte(self):
        with self.assertRaises(ValueError):
            self.serializer._normalize_epub_path(
                "chapter\x00.xhtml",
            )

    def test_rejects_invalid_base_directory(self):
        with self.assertRaises(ValueError):
            self.serializer._normalize_epub_path(
                "chapter.xhtml",
                "../outside",
            )


class EPUBTextParserTests(SimpleTestCase):

    def test_extracts_visible_text(self):
        parser = EPUBTextParser()

        parser.feed(
            "<html><body><p>Hello</p><p>World</p></body></html>"
        )

        self.assertEqual(
            parser.get_text(),
            "Hello\nWorld",
        )

    def test_ignores_script_and_style_content(self):
        parser = EPUBTextParser()

        parser.feed(
            """
            <p>Visible text</p>
            <script>secret_script()</script>
            <style>.hidden { display: none; }</style>
            <p>Second paragraph</p>
            """
        )

        result = parser.get_text()

        self.assertIn("Visible text", result)
        self.assertIn("Second paragraph", result)
        self.assertNotIn("secret_script", result)
        self.assertNotIn("display: none", result)

    def test_collapses_excessive_whitespace(self):
        parser = EPUBTextParser()

        parser.feed(
            "<p>  First   text </p><p>Second</p>"
        )

        self.assertEqual(
            parser.get_text(),
            "First text\nSecond",
        )

    def test_handles_nested_script_tags(self):
        parser = EPUBTextParser()

        parser.feed(
            "<div>Before<script><script>hidden</script>"
            "</script>After</div>"
        )

        result = parser.get_text()

        self.assertIn("Before", result)
        self.assertIn("After", result)
        self.assertNotIn("hidden", result)


class EPUBArchiveSecurityTests(SimpleTestCase):

    def setUp(self):
        self.serializer = ResourceCreateSerializer()

    def make_info(
        self,
        filename="mimetype",
        file_size=20,
        compress_size=20,
        flag_bits=0,
        compress_type=0,
    ):
        return SimpleNamespace(
            filename=filename,
            file_size=file_size,
            compress_size=compress_size,
            flag_bits=flag_bits,
            compress_type=compress_type,
        )

    def make_archive(self, infos):
        archive = SimpleNamespace()
        archive.infolist = lambda: infos

        return archive

    def test_rejects_empty_archive(self):
        archive = self.make_archive([])

        with self.assertRaises(ValueError):
            self.serializer._validate_epub_archive(archive)

    def test_rejects_too_many_entries(self):
        infos = [
            self.make_info(filename=f"file_{i}.txt")
            for i in range(
                self.serializer.MAX_EPUB_ENTRIES + 1
            )
        ]

        archive = self.make_archive(infos)

        with self.assertRaises(ValueError):
            self.serializer._validate_epub_archive(archive)

    def test_rejects_encrypted_entry(self):
        info = self.make_info(
            filename="mimetype",
            flag_bits=0x1,
        )

        archive = self.make_archive([info])

        with self.assertRaises(ValueError):
            self.serializer._validate_epub_archive(archive)

    def test_rejects_entry_larger_than_allowed_limit(self):
        info = self.make_info(
            filename="mimetype",
            file_size=self.serializer.MAX_EPUB_ENTRY_SIZE + 1,
        )

        archive = self.make_archive([info])

        with self.assertRaises(ValueError):
            self.serializer._validate_epub_archive(archive)

    def test_rejects_total_uncompressed_size_over_limit(self):
        first = self.make_info(
            filename="first.bin",
            file_size=150 * 1024 * 1024,
        )

        second = self.make_info(
            filename="second.bin",
            file_size=150 * 1024 * 1024,
        )

        archive = self.make_archive([first, second])

        with self.subTest(
            condition="total uncompressed size exceeds limit"
        ):
            original_limit = self.serializer.MAX_EPUB_ENTRY_SIZE

            try:
                self.serializer.MAX_EPUB_ENTRY_SIZE = (
                    200 * 1024 * 1024
                )

                with self.assertRaises(ValueError):
                    self.serializer._validate_epub_archive(archive)

            finally:
                self.serializer.MAX_EPUB_ENTRY_SIZE = original_limit

    def test_rejects_suspicious_compression_ratio(self):
        info = self.make_info(
            filename="large.txt",
            file_size=2 * 1024 * 1024,
            compress_size=1,
        )

        archive = self.make_archive([info])

        with self.assertRaises(ValueError):
            self.serializer._validate_epub_archive(archive)

    def test_rejects_duplicate_normalized_names(self):
        first = self.make_info(
            filename="OEBPS/./chapter.xhtml",
        )

        second = self.make_info(
            filename="OEBPS/chapter.xhtml",
        )

        archive = self.make_archive([first, second])

        with self.assertRaises(ValueError):
            self.serializer._validate_epub_archive(archive)

    def test_rejects_path_traversal_in_archive_entry(self):
        info = self.make_info(
            filename="../outside.txt",
        )

        archive = self.make_archive([info])

        with self.assertRaises(ValueError):
            self.serializer._validate_epub_archive(archive)

    def test_rejects_absolute_archive_entry(self):
        info = self.make_info(
            filename="/outside.txt",
        )

        archive = self.make_archive([info])

        with self.assertRaises(ValueError):
            self.serializer._validate_epub_archive(archive)

    def test_rejects_wrong_first_entry(self):
        info = self.make_info(
            filename="chapter.xhtml",
        )

        archive = self.make_archive([info])

        with self.assertRaises(ValueError):
            self.serializer._validate_epub_archive(archive)

class EPUBTextSizeLimitTests(SimpleTestCase):

    def setUp(self):
        self.serializer = ResourceCreateSerializer()
        self.serializer.MAX_EPUB_TEXT_SIZE = 16

    def make_package(self):
        manifest_items = {
            "chapter1": {
                "media_type": "application/xhtml+xml",
                "path": "chapter1.xhtml",
            },
            "chapter2": {
                "media_type": "application/xhtml+xml",
                "path": "chapter2.xhtml",
            },
        }

        spine_items = [
            SimpleNamespace(attrib={"idref": "chapter1"}),
            SimpleNamespace(attrib={"idref": "chapter2"}),
        ]

        return manifest_items, spine_items

    def run_extraction(self, chapter_contents):
        uploaded_file = BytesIO(b"fake epub")

        manifest_items, spine_items = self.make_package()

        self.serializer._epub_package_cache = (
            uploaded_file,
            manifest_items,
            spine_items,
        )

        with (
            patch(
                "resources.serializers.zipfile.ZipFile"
            ) as mocked_zip,
            patch.object(
                self.serializer,
                "_read_epub_member",
                side_effect=chapter_contents,
            ),
        ):
            mocked_zip.return_value.__enter__.return_value = MagicMock()

            result = self.serializer._extract_epub_text(
                uploaded_file
            )

        return result

    def test_rejects_total_chapter_text_over_limit(self):
        with self.assertRaises(ValueError):
            self.run_extraction([
                b"<p>A</p>",
                b"<p>BB</p>",
            ])

    def test_accepts_total_chapter_text_at_exact_limit(self):
        self.serializer.MAX_EPUB_TEXT_SIZE = 17

        result = self.run_extraction([
            b"<p>A</p>",
            b"<p>BB</p>",
        ])

        self.assertEqual(result, "A\n\nBB")