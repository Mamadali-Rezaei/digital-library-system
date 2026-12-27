import hashlib
import logging
import multiprocessing
import os
import posixpath
import re
import tempfile
import uuid
import zipfile
import jdatetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET

from pypdf import PdfReader

from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework import serializers
from rest_framework.exceptions import APIException

from catalog.models import Author, Category, Publisher, Tag
from .models import (
    CalendarType,
    Edition,
    EditionPublisher,
    EditionTranslator,
    FileVersion,
    Resource,
    ResourceAuthor,
)

from .pdf_extraction import (
    PDFExtractionJob,
    _extract_pdf_text_worker,
)

logger = logging.getLogger(__name__)


class DuplicateFileError(APIException):
    """خطای ثبت محتوای فایلی که قبلاً در سامانه وجود دارد."""

    status_code = 409
    default_detail = "این فایل قبلاً در سامانه ثبت شده است."
    default_code = "duplicate_file"


class FileStorageCleanupError(APIException):
    """خطای پاک‌سازی فایل‌های ذخیره‌شده پس از شکست عملیات."""

    status_code = 500
    default_detail = (
        "ثبت اطلاعات با مشکل مواجه شد. "
        "لطفاً مجدداً تلاش کنید."
    )
    default_code = "file_storage_cleanup_failed"


class EPUBTextParser(HTMLParser):
    """استخراج متن قابل‌نمایش از محتوای HTML و XHTML کتاب."""

    #جاوا اسکریپت و CSS متن کناب نیست.
    SKIPPED_TAGS = {"script", "style"}

    BLOCK_TAGS = {
        "p", "div", "br", "li",
        "h1", "h2", "h3", "h4", "h5", "h6",
        "tr", "section", "article",
        "blockquote", "pre", "ul", "ol",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text_parts = []
        self.skip_depth = 0

    def _add_block_separator(self):
        if self.text_parts and self.text_parts[-1] != "\n":
            self.text_parts.append("\n")

    def handle_starttag(self, tag, _attrs):
        tag = tag.lower()

        if tag in self.SKIPPED_TAGS:
            self.skip_depth += 1
            return

        if not self.skip_depth and tag in self.BLOCK_TAGS:
            self._add_block_separator()

    def handle_endtag(self, tag):
        tag = tag.lower()

        if tag in self.SKIPPED_TAGS:
            if self.skip_depth:
                self.skip_depth -= 1
            return

        if not self.skip_depth and tag in self.BLOCK_TAGS:
            self._add_block_separator()

    def handle_data(self, data):
        if not self.skip_depth and data:
            self.text_parts.append(data)

    def get_text(self):
        text = "".join(self.text_parts)

        # حذف فاصله‌های اضافی بدون شکستن متن تگ‌های درون‌خطی
        text = re.sub(r"[ \t\f\v]+", " ", text)
        text = re.sub(r" *\n *", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)

        return text.strip()

class ResourceCreateSerializer(serializers.Serializer):
    """دریافت و ثبت اثر، ویرایش و فایل آن."""

    MAX_FILE_SIZE = 50 * 1024 * 1024
    MAX_PDF_PAGES = 500
    MAX_PDF_TEXT_SIZE = 50 * 1024 * 1024
    MAX_PDF_PROCESSING_TIME = 30
    MAX_EPUB_ENTRIES = 2000
    MAX_EPUB_ENTRY_SIZE = 50 * 1024 * 1024
    MAX_EPUB_TOTAL_SIZE = 250 * 1024 * 1024
    MAX_EPUB_COMPRESSION_RATIO = 200
    MAX_EPUB_XML_SIZE = 1 * 1024 * 1024
    MAX_EPUB_TEXT_SIZE = 250 * 1024 * 1024

    EPUB_MIMETYPE = b"application/epub+zip"
    EPUB_CONTAINER_PATH = "META-INF/container.xml"
    EPUB_CONTAINER_NAMESPACE = (
        "{urn:oasis:names:tc:opendocument:xmlns:container}"
    )
    EPUB_OPF_MEDIA_TYPE = "application/oebps-package+xml"
    EPUB_TEXT_MEDIA_TYPES = {
        "application/xhtml+xml",
        "text/html",
    }

    # اطلاعات عمومی اثر
    title = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
    )
    resource_description = serializers.CharField(
        required=False,
        allow_blank=True,
    )
    resource_type = serializers.ChoiceField(
        choices=Resource.ResourceType.choices,
        required=False,
        default=Resource.ResourceType.BOOK,
    )
    authors = serializers.PrimaryKeyRelatedField(
        queryset=Author.objects.all(),
        many=True,
        required=False,
    )
    categories = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        many=True,
        required=False,
    )
    tags = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(),
        many=True,
        required=False,
    )

    # اطلاعات اختصاصی ویرایش
    edition_description = serializers.CharField(
        required=False,
        allow_blank=True,
    )
    edition_number = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
    )
    printing_number = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
    )
    language = serializers.CharField(
        max_length=50,
        required=False,
        allow_blank=True,
    )
    publication_year = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
    )
    calendar_type = serializers.ChoiceField(
        choices=CalendarType.choices,
        required=False,
        allow_null=True,
    )
    isbn = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    access_policy = serializers.ChoiceField(
        choices=Edition.AccessPolicy.choices,
        required=False,
        allow_blank=True,
    )
    required_plan_level = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=2,
    )
    publication_status = serializers.ChoiceField(
        choices=Edition.PublicationStatus.choices,
        required=False,
        default=Edition.PublicationStatus.DRAFT,
    )
    publishers = serializers.PrimaryKeyRelatedField(
        queryset=Publisher.objects.all(),
        many=True,
        required=False,
    )
    translators = serializers.PrimaryKeyRelatedField(
        queryset=Author.objects.all(),
        many=True,
        required=False,
    )

    # فایل اصلی و تصویر جلد
    file = serializers.FileField(
        required=False,
        allow_null=True,
    )
    cover_image = serializers.ImageField(
        required=False,
        allow_null=True,
    )

    def _calculate_sha256(self, uploaded_file):
        """محاسبه هش SHA256 با خواندن تدریجی فایل."""

        sha256 = hashlib.sha256()

        try:
            #استفاده از chunks() برای کاهش هزینه در استفاده از رم است.
            #chunks() فایل را تکه تکه میخواند.
            for chunk in uploaded_file.chunks():
                sha256.update(chunk)
        finally:
            uploaded_file.seek(0)

        return sha256.hexdigest()

    def _extract_pdf_text(self, uploaded_file):
        """استخراج متن PDF در Process مستقل با محدودیت زمانی."""

        uploaded_file.seek(0)

        input_path = None
        output_path = None
        parent_connection = None
        process = None

        try:
            # ایجاد فایل موقت برای انتقال فایل به Process فرزند
            with tempfile.NamedTemporaryFile(
                suffix=".pdf",
                delete=False,
            ) as input_temp:
                input_path = input_temp.name

                for chunk in uploaded_file.chunks():
                    input_temp.write(chunk)

            # ایجاد فایل موقت برای دریافت متن استخراج‌شده
            with tempfile.NamedTemporaryFile(
                suffix=".txt",
                delete=False,
            ) as output_temp:
                output_path = output_temp.name

            multiprocessing_context = multiprocessing.get_context("spawn")

            parent_connection, child_connection = (
                multiprocessing_context.Pipe(duplex=False)
            )

            job = PDFExtractionJob(
                input_path=input_path,
                output_path=output_path,
                max_pages=self.MAX_PDF_PAGES,
                max_text_size=self.MAX_PDF_TEXT_SIZE,
            )

            process = multiprocessing_context.Process(
                target=_extract_pdf_text_worker,
                args=(job, child_connection),
            )

            process.start()
            child_connection.close()

            process.join(self.MAX_PDF_PROCESSING_TIME)

            # توقف Process در صورت عبور از محدودیت زمانی
            if process.is_alive():
                process.terminate()
                process.join()

                raise ValueError(
                    "زمان پردازش فایل PDF بیش از حد مجاز است."
                )

            if process.exitcode != 0:
                raise ValueError(
                    "پردازش فایل PDF با خطا مواجه شد."
                )

            if not parent_connection.poll():
                raise ValueError(
                    "نتیجه استخراج متن PDF دریافت نشد."
                )

            status, error_message = parent_connection.recv()

            if status != "success":
                raise ValueError(
                    error_message or "استخراج متن PDF ناموفق بود."
                )

            with open(output_path, "r", encoding="utf-8") as output_file:
                return output_file.read()

        finally:
            uploaded_file.seek(0)

            if parent_connection is not None:
                parent_connection.close()

            if process is not None and process.is_alive():
                process.terminate()
                process.join()

            for temporary_path in (input_path, output_path):
                if temporary_path and os.path.exists(temporary_path):
                    try:
                        os.remove(temporary_path)
                    except OSError:
                        logger.exception(
                            "Failed to remove temporary PDF processing file."
                        )

    def _normalize_epub_path(self, path, base_directory=""):
        """نرمال‌سازی مسیر EPUB و جلوگیری از خروج از ریشه آرشیو."""

        path = unquote(path or "")

        if (
            not path
            or "\\" in path
            or "\x00" in path
            or path.startswith("/")
            or ":" in path.split("/")[0]
        ):
            raise ValueError("مسیر فایل EPUB معتبر نیست.")

        normalized_base = posixpath.normpath(base_directory)

        if normalized_base in ("", "."):
            normalized_base = ""

        if (
            normalized_base == ".."
            or normalized_base.startswith("../")
            or normalized_base.startswith("/")
        ):
            raise ValueError("مسیر پایه EPUB معتبر نیست.")

        normalized_path = posixpath.normpath(
            posixpath.join(normalized_base, path)
        )

        if (
            normalized_path in ("", ".", "..")
            or normalized_path.startswith("../")
            or normalized_path.startswith("/")
        ):
            raise ValueError("مسیر فایل خارج از محدوده EPUB است.")

        return normalized_path

    def _validate_epub_archive(self, epub):
        """بررسی امنیت آرشیو ZIP و الزامات پایه EPUB."""

        # در این مرحله فقط ساختار آرشیو و محدودیت‌های امنیتی بررسی می‌شوند.
        # استخراج متن فصل‌ها در تابع جداگانه انجام خواهد شد.

        infos = epub.infolist()

        # ZIP خالی یا آرشیو دارای تعداد ورودی غیرمجاز پذیرفته نمی‌شود.
        if not infos or len(infos) > self.MAX_EPUB_ENTRIES:
            raise ValueError("تعداد فایل‌های داخل EPUB مجاز نیست.")

        normalized_names = set()
        total_uncompressed_size = 0

        for info in infos:
            filename = info.filename

            # مسیرهای مطلق، مسیرهای خارج از آرشیو و نام‌های نامعتبر رد می‌شوند.
            path_parts = filename.rstrip("/").split("/")

            if (
                not filename
                or "\x00" in filename
                or "\\" in filename
                or filename.startswith("/")
                or ".." in path_parts
                or ":" in path_parts[0]
            ):
                raise ValueError(
                    "مسیر یکی از فایل‌های EPUB معتبر نیست."
                )

            normalized_name = posixpath.normpath(filename)

            if normalized_name in ("", ".", ".."):
                raise ValueError(
                    "مسیر یکی از فایل‌های EPUB معتبر نیست."
                )

            if normalized_name in normalized_names:
                raise ValueError(
                    "فایل تکراری در آرشیو EPUB وجود دارد."
                )

            normalized_names.add(normalized_name)

            # فایل‌های رمزگذاری‌شده پذیرفته نمی‌شوند.
            if info.flag_bits & 0x1:
                raise ValueError(
                    "آرشیو EPUB نباید شامل فایل رمزگذاری‌شده باشد."
                )

            # محدودیت اندازه هر فایل داخلی
            if info.file_size > self.MAX_EPUB_ENTRY_SIZE:
                raise ValueError(
                    "حجم یکی از فایل‌های داخلی EPUB بیش از حد مجاز است."
                )

            # محدودیت مجموع حجم فایل‌های بازشده
            total_uncompressed_size += info.file_size

            if total_uncompressed_size > self.MAX_EPUB_TOTAL_SIZE:
                raise ValueError(
                    "حجم بازشده‌ی آرشیو EPUB بیش از حد مجاز است."
                )

            # بررسی نسبت فشرده‌سازی برای شناسایی آرشیوهای مشکوک
            if info.file_size > 1024 * 1024:
                if info.compress_size == 0:
                    raise ValueError(
                        "ساختار فشرده‌سازی EPUB معتبر نیست."
                    )

                compression_ratio = (
                    info.file_size / info.compress_size
                )

                if compression_ratio > self.MAX_EPUB_COMPRESSION_RATIO:
                    raise ValueError(
                        "نسبت فشرده‌سازی یکی از فایل‌های EPUB غیرمجاز است."
                    )

        # فایل mimetype باید اولین عضو آرشیو باشد.
        if infos[0].filename != "mimetype":
            raise ValueError(
                "فایل mimetype باید اولین عضو EPUB باشد."
            )

        mimetype_info = epub.getinfo("mimetype")

        if (
            mimetype_info.file_size != len(self.EPUB_MIMETYPE)
            or mimetype_info.compress_type != zipfile.ZIP_STORED
            or self._read_epub_member(
                epub, "mimetype", len(self.EPUB_MIMETYPE)
            ) != self.EPUB_MIMETYPE
        ):
            raise ValueError("قالب فایل EPUB معتبر نیست.")

        return normalized_names

    def _read_epub_member(self, epub, path, max_size):
        """خواندن محدودشده‌ی یک فایل از داخل آرشیو EPUB."""

        info = epub.getinfo(path)

        if info.file_size > max_size:
            raise ValueError(
                "حجم فایل داخلی EPUB بیش از حد مجاز است."
            )

        with epub.open(info, "r") as member:
            content = member.read(max_size + 1)

        if len(content) > max_size:
            raise ValueError(
                "حجم فایل داخلی EPUB بیش از حد مجاز است."
            )

        return content

    def _get_epub_package(self, epub):
        """خواندن و اعتبارسنجی container، فایل OPF، manifest و spine."""

        # این تابع جایگزین اعتبارسنجی تکراری در دو بخش قبلی شده است.
        # هم اعتبارسنجی فایل و هم استخراج متن از همین نتیجه استفاده می‌کنند.

        self._validate_epub_archive(epub)

        container_content = self._read_epub_member(
            epub,
            self.EPUB_CONTAINER_PATH,
            self.MAX_EPUB_XML_SIZE,
        )
        container_root = ET.fromstring(container_content)

        rootfile = container_root.find(
            f".//{self.EPUB_CONTAINER_NAMESPACE}rootfile"
        )

        if rootfile is None:
            raise ValueError("فایل OPF در EPUB مشخص نشده است.")

        if (
            rootfile.attrib.get("media-type")
            != self.EPUB_OPF_MEDIA_TYPE
        ):
            raise ValueError("نوع فایل OPF معتبر نیست.")

        opf_path = self._normalize_epub_path(
            rootfile.attrib.get("full-path", "")
        )
        opf_content = self._read_epub_member(
            epub,
            opf_path,
            self.MAX_EPUB_XML_SIZE,
        )
        package_root = ET.fromstring(opf_content)

        if package_root.tag.rsplit("}", 1)[-1] != "package":
            raise ValueError("ساختار فایل OPF معتبر نیست.")

        manifest = package_root.find(".//{*}manifest")
        spine = package_root.find(".//{*}spine")

        if manifest is None or spine is None:
            raise ValueError("ساختار کتاب EPUB ناقص است.")

        opf_directory = posixpath.dirname(opf_path)
        manifest_items = {}

        # بررسی شناسه‌ها و مسیر فایل‌های معرفی‌شده در manifest
        for item in manifest.findall("{*}item"):
            item_id = item.attrib.get("id")
            href = item.attrib.get("href")
            media_type = item.attrib.get("media-type")

            if not item_id or not href or not media_type:
                raise ValueError(
                    "اطلاعات یکی از فایل‌های manifest ناقص است."
                )

            if item_id in manifest_items:
                raise ValueError(
                    "شناسه تکراری در manifest وجود دارد."
                )

            href = href.split("#", 1)[0].split("?", 1)[0]
            item_path = self._normalize_epub_path(
                href,
                opf_directory,
            )

            # وجود تمام فایل‌های معرفی‌شده در manifest بررسی می‌شود.
            epub.getinfo(item_path)

            manifest_items[item_id] = {
                "path": item_path,
                "media_type": media_type,
            }

        # بررسی ارجاع‌های spine و ترتیب فصل‌ها
        spine_items = spine.findall("{*}itemref")

        if not spine_items:
            raise ValueError("فایل spine فاقد فصل است.")

        for itemref in spine_items:
            item_id = itemref.attrib.get("idref")

            if not item_id or item_id not in manifest_items:
                raise ValueError(
                    "یکی از ارجاع‌های spine در manifest وجود ندارد."
                )

        return manifest_items, spine_items

    def _validate_file_content(self, uploaded_file):
        """بررسی ساختار واقعی فایل PDF یا EPUB."""


        self._epub_package_cache = None


        extension = Path(uploaded_file.name).suffix.lower()

        if extension not in {".pdf", ".epub"}:
            raise serializers.ValidationError(
                "فقط فایل‌های PDF و EPUB قابل بارگذاری هستند."
            )

        uploaded_file.seek(0)

        if extension == ".pdf":
            try:
                reader = PdfReader(uploaded_file, strict=True)

                if reader.is_encrypted:
                    raise serializers.ValidationError(
                        "فایل PDF رمزگذاری شده است و قابل پردازش نیست."
                    )

                page_count = len(reader.pages)

                if page_count == 0:
                    raise serializers.ValidationError(
                        "فایل PDF باید حداقل یک صفحه داشته باشد."
                    )

                if page_count > self.MAX_PDF_PAGES:
                    raise serializers.ValidationError(
                        "تعداد صفحات PDF نباید بیشتر از ۵۰۰ صفحه باشد."
                    )

            except serializers.ValidationError:
                raise

            except Exception as error:
                raise serializers.ValidationError(
                    "فایل PDF معتبر نیست یا ساختار آن آسیب دیده است."
                ) from error

            finally:
                uploaded_file.seek(0)

            return extension

        try:
            with zipfile.ZipFile(uploaded_file) as epub:
                manifest_items, spine_items = self._get_epub_package(epub)

                # نگهداری نتیجه اعتبارسنجی برای استفاده هنگام استخراج متن
                self._epub_package_cache = (
                    uploaded_file,
                    manifest_items,
                    spine_items,
                )

        except Exception as error:
            raise serializers.ValidationError(
                "فایل EPUB معتبر نیست یا ساختار آن آسیب دیده است."
            ) from error

        finally:
            uploaded_file.seek(0)

        return extension

    def _extract_epub_text(self, uploaded_file):
        """استخراج متن فصل‌های EPUB بر اساس ترتیب spine؛ بدون OCR."""

        uploaded_file.seek(0)

        try:
            cached_package = getattr(
                self,
                "_epub_package_cache",
                None,
            )

            if (
                cached_package is not None
                and cached_package[0] is uploaded_file
            ):
                manifest_items = cached_package[1]
                spine_items = cached_package[2]

            else:
                with zipfile.ZipFile(uploaded_file) as epub:
                    manifest_items, spine_items = self._get_epub_package(
                        epub
                    )

            extracted_chapters = []
            total_chapter_size = 0

            with zipfile.ZipFile(uploaded_file) as epub:

                for itemref in spine_items:
                    item_id = itemref.attrib.get("idref")
                    item = manifest_items[item_id]
                    media_type = item["media_type"]

                    if media_type not in self.EPUB_TEXT_MEDIA_TYPES:
                        continue

                    chapter_content = self._read_epub_member(
                        epub,
                        item["path"],
                        self.MAX_EPUB_ENTRY_SIZE,
                    )

                    total_chapter_size += len(chapter_content)

                    if total_chapter_size > self.MAX_EPUB_TEXT_SIZE:
                        raise ValueError(
                            "حجم محتوای متنی EPUB بیش از حد مجاز است."
                        )

                    html_content = chapter_content.decode(
                        "utf-8-sig",
                        errors="replace",
                    )

                    parser = EPUBTextParser()
                    parser.feed(html_content)
                    parser.close()

                    chapter_text = parser.get_text()

                    if chapter_text:
                        extracted_chapters.append(chapter_text)

            return "\n\n".join(extracted_chapters).strip()

        finally:
            uploaded_file.seek(0)

    def validate_file(self, uploaded_file):
        """اعتبارسنجی اندازه و محتوای فایل بارگذاری‌شده."""

        if uploaded_file.size == 0:
            raise serializers.ValidationError(
                "فایل انتخاب‌شده خالی است."
            )

        if uploaded_file.size > self.MAX_FILE_SIZE:
            raise serializers.ValidationError(
                "حجم فایل نباید بیشتر از ۵۰ مگابایت باشد."
            )

        self._validate_file_content(uploaded_file)
        return uploaded_file


    def _validate_unique_relations(self, attrs):
        """جلوگیری از ثبت شناسه تکراری در روابط."""

        relation_fields = (
            "authors",
            "categories",
            "tags",
            "publishers",
            "translators",
        )

        errors = {}

        for field in relation_fields:
            objects = attrs.get(field, [])
            object_ids = [obj.pk for obj in objects]

            if len(object_ids) != len(set(object_ids)):
                errors[field] = (
                    "انتخاب تکراری برای این فیلد مجاز نیست."
                )

        if errors:
            raise serializers.ValidationError(errors)


    def validate(self, attrs):
        """بررسی قوانین انتشار و ارتباط اطلاعات اثر و ویرایش."""

        self._validate_unique_relations(attrs)

        status = attrs.get(
            "publication_status",
            getattr(
                self.instance,
                "publication_status",
                Edition.PublicationStatus.DRAFT,
            ),
        )

        if (
            self.instance is None
            and status == Edition.PublicationStatus.ARCHIVED
        ):
            raise serializers.ValidationError({
                "publication_status": (
                    "هنگام ثبت اولیه، فقط پیش‌نویس یا انتشار قابل انتخاب است."
                )
            })

        title = attrs.get(
            "title",
            getattr(self.instance, "title", ""),
        ).strip()

        authors = attrs.get(
            "authors",
            [],
        )
        categories = attrs.get(
            "categories",
            [],
        )
        language = attrs.get(
            "language",
            getattr(self.instance, "language", ""),
        ).strip()

        access_policy = attrs.get(
            "access_policy",
            getattr(self.instance, "access_policy", ""),
        )

        uploaded_file = attrs.get("file")

        publication_year = attrs.get(
            "publication_year",
            getattr(self.instance, "publication_year", None),
        )

        calendar_type = attrs.get(
            "calendar_type",
            getattr(self.instance, "calendar_type", None),
        )

        plan_level = attrs.get(
            "required_plan_level",
            getattr(self.instance, "required_plan_level", None),
        )

        # بررسی ارتباط سال انتشار و نوع تقویم
        if publication_year is not None and calendar_type is None:
            raise serializers.ValidationError({
                "calendar_type": (
                    "با ثبت سال انتشار، انتخاب نوع تقویم الزامی است."
                )
            })

        if publication_year is None and calendar_type is not None:
            raise serializers.ValidationError({
                "publication_year": (
                    "برای انتخاب نوع تقویم، ثبت سال انتشار الزامی است."
                )
            })

        # جلوگیری از ثبت سال انتشار در آینده
        if publication_year is not None and calendar_type is not None:
            today = timezone.localdate()

            if calendar_type == CalendarType.JALALI:
                current_year = jdatetime.date.fromgregorian(
                    date=today
                ).year
            else:
                current_year = today.year

            if publication_year > current_year:
                raise serializers.ValidationError({
                    "publication_year": (
                        f"سال انتشار نمی‌تواند از سال جاری "
                        f"تقویم انتخاب‌شده ({current_year}) بیشتر باشد."
                    )
                })

        # بررسی سطح اشتراک
        if access_policy == Edition.AccessPolicy.SUBSCRIPTION:
            if plan_level not in [1, 2]:
                raise serializers.ValidationError({
                    "required_plan_level": (
                        "برای دسترسی اشتراکی، سطح اشتراک ۱ یا ۲ الزامی است."
                    )
                })
        elif plan_level is not None:
            raise serializers.ValidationError({
                "required_plan_level": (
                    "ثبت سطح اشتراک فقط برای سیاست دسترسی اشتراکی مجاز است."
                )
            })

        # بررسی الزامات انتشار
        if status == Edition.PublicationStatus.PUBLISHED:
            errors = {}

            if not title:
                errors["title"] = "برای انتشار، عنوان اثر الزامی است."

            if not authors:
                errors["authors"] = (
                    "برای انتشار، حداقل یک نویسنده الزامی است."
                )

            if not categories:
                errors["categories"] = (
                    "برای انتشار، حداقل یک دسته‌بندی الزامی است."
                )

            if not language:
                errors["language"] = "برای انتشار، زبان اثر الزامی است."

            if not access_policy:
                errors["access_policy"] = (
                    "برای انتشار، تعیین سیاست دسترسی الزامی است."
                )

            if uploaded_file is None:
                errors["file"] = (
                    "برای انتشار، بارگذاری فایل اصلی الزامی است."
                )

            if errors:
                raise serializers.ValidationError(errors)

        # محاسبه هش و بررسی فایل‌های ثبت‌شده، حتی نسخه‌های حذف‌شده.
        if uploaded_file is not None:
            file_hash = self._calculate_sha256(uploaded_file)

            if FileVersion.objects.filter(file_hash=file_hash).exists():
                raise DuplicateFileError()

            attrs["calculated_file_hash"] = file_hash

        attrs["title"] = title
        attrs["language"] = language

        isbn = attrs.get(
            "isbn",
            getattr(self.instance, "isbn", None),
        )

        attrs["isbn"] = (
            isbn.strip() or None
            if isbn is not None
            else None
        )

        return attrs


    def _delete_created_files(self, created_files):
        """پاک‌سازی تمام فایل‌های ذخیره‌شده و ثبت خطاهای احتمالی."""

        cleanup_failed = False

        for storage, path in created_files:
            try:
                storage.delete(path)

            except Exception:
                cleanup_failed = True

                logger.exception(
                    "Failed to delete stored file during cleanup."
                )

        return not cleanup_failed

    def create(self, validated_data):
        """ثبت اتمیک اثر، ویرایش، ارتباط‌ها و نسخه اولیه فایل."""

        authors = validated_data.pop("authors", [])
        categories = validated_data.pop("categories", [])
        tags = validated_data.pop("tags", [])
        publishers = validated_data.pop("publishers", [])
        translators = validated_data.pop("translators", [])

        uploaded_file = validated_data.pop("file", None)
        cover_image = validated_data.pop("cover_image", None)
        file_hash = validated_data.pop("calculated_file_hash", None)

        # استخراج متن فایل پیش از شروع تراکنش دیتابیس
        extracted_text = ""

        if uploaded_file is not None:
            extension = Path(uploaded_file.name).suffix.lower()

            try:
                if extension == ".pdf":
                    extracted_text = self._extract_pdf_text(uploaded_file)

                    if not extracted_text:
                        raise serializers.ValidationError({
                            "file": (
                                "این فایل فاقد متن قابل استخراج است. "
                                "فایل‌های PDF اسکن‌شده پذیرفته نمی‌شوند."
                            )
                        })

                elif extension == ".epub":
                    extracted_text = self._extract_epub_text(uploaded_file)

                    if not extracted_text:
                        raise serializers.ValidationError({
                            "file": (
                                "هیچ متن قابل استفاده‌ای از فایل EPUB استخراج نشد."
                            )
                        })

            except serializers.ValidationError:
                raise

            except Exception:
                logger.exception(
                    "File text extraction failed for uploaded file."
                )

                raise serializers.ValidationError({
                    "file": (
                        "بارگذاری فایل با مشکل مواجه شد. "
                        "لطفاً مجدداً تلاش کنید."
                    )
                })

        request = self.context["request"]
        created_files = []

        resource_data = {
            "title": validated_data.pop("title", ""),
            "description": validated_data.pop(
                "resource_description", ""
            ),
            "resource_type": validated_data.pop(
                "resource_type",
                Resource.ResourceType.BOOK,
            ),
            "created_by": request.user,
        }

        edition_fields = (
            "edition_description",
            "edition_number",
            "printing_number",
            "language",
            "publication_year",
            "calendar_type",
            "isbn",
            "access_policy",
            "required_plan_level",
            "publication_status",
        )

        edition_data = {}

        for field in edition_fields:
            if field in validated_data:
                model_field = (
                    "description"
                    if field == "edition_description"
                    else field
                )
                edition_data[model_field] = validated_data.pop(field)

        try:
            with transaction.atomic():

                # ایجاد اثر اصلی
                resource = Resource.objects.create(**resource_data)

                # ثبت نویسندگان با حفظ ترتیب انتخاب‌شده
                ResourceAuthor.objects.bulk_create([
                    ResourceAuthor(
                        resource=resource,
                        author=author,
                        author_order=index,
                    )
                    for index, author in enumerate(authors, start=1)
                ])

                resource.categories.set(categories)
                resource.tags.set(tags)

                # ایجاد ویرایش مستقل
                edition = Edition.objects.create(
                    resource=resource,
                    **edition_data,
                )

                # ثبت ناشران
                EditionPublisher.objects.bulk_create([
                    EditionPublisher(
                        edition=edition,
                        publisher=publisher,
                    )
                    for publisher in publishers
                ])

                # ثبت مترجمان با حفظ ترتیب
                EditionTranslator.objects.bulk_create([
                    EditionTranslator(
                        edition=edition,
                        translator=translator,
                        translator_order=index,
                    )
                    for index, translator in enumerate(translators, start=1)
                ])

                # ثبت تصویر جلد
                if cover_image is not None:
                    cover_name = (
                        f"{uuid.uuid4().hex}"
                        f"{Path(cover_image.name).suffix.lower()}"
                    )

                    cover_storage = Edition._meta.get_field(
                        "cover_image"
                    ).storage

                    stored_cover_path = cover_storage.save(
                        f"resource_covers/{cover_name}",
                        cover_image,
                    )

                    # ثبت مسیر واقعی قبل از ذخیره رکورد دیتابیس
                    created_files.append((
                        cover_storage,
                        stored_cover_path,
                    ))

                    edition.cover_image.name = stored_cover_path
                    edition.save(update_fields=["cover_image"])

                    created_files[-1] = (
                        edition.cover_image.storage,
                        edition.cover_image.name,
                    )

                # ثبت نسخه اولیه فایل
                if uploaded_file is not None:
                    extension = Path(uploaded_file.name).suffix.lower()
                    safe_name = f"{uuid.uuid4().hex}{extension}"

                    file_storage = FileVersion._meta.get_field(
                        "file"
                    ).storage

                    stored_file_path = file_storage.save(
                        f"resource_files/{safe_name}",
                        uploaded_file,
                    )

                    # ثبت مسیر واقعی قبل از ایجاد رکورد دیتابیس
                    created_files.append((
                        file_storage,
                        stored_file_path,
                    ))

                    file_version = FileVersion.objects.create(
                        edition=edition,
                        file=stored_file_path,
                        file_hash=file_hash,
                        version_number=1,
                        is_current=True,
                        processing_status=(
                            FileVersion.ProcessingStatus.COMPLETED
                        ),
                        extracted_text=extracted_text,
                        created_by=request.user,
                    )

                    created_files[-1] = (
                        file_version.file.storage,
                        file_version.file.name,
                    )

        except IntegrityError as error:
            # پاک‌سازی فایل‌ها پس از شکست تراکنش
            cleanup_successful = self._delete_created_files(
                created_files
            )

            if not cleanup_successful:
                raise FileStorageCleanupError() from error

            # مدیریت تداخل درخواست‌های هم‌زمان برای ثبت فایل یکسان
            if (
                file_hash
                and FileVersion.objects.filter(file_hash=file_hash).exists()
            ):
                raise DuplicateFileError() from error

            raise

        except Exception as error:
            # پاک‌سازی فایل‌ها پس از شکست عملیات
            cleanup_successful = self._delete_created_files(
                created_files
            )

            if not cleanup_successful:
                raise FileStorageCleanupError() from error

            raise
        return resource

    def to_representation(self, instance):
        """ساخت پاسخ فارسی پس از ثبت موفق اثر و ویرایش."""

        edition = instance.editions.order_by(
            "-library_edition_number"
        ).first()

        file_version = None

        if edition is not None:
            file_version = FileVersion.objects.filter(
                edition=edition,
                is_current=True,
                is_deleted=False,
            ).first()

        return {
            "message": "منبع با موفقیت ثبت شد.",
            "resource_id": instance.pk,
            "edition_id": edition.pk if edition else None,
            "file_version_id": (
                file_version.pk if file_version else None
            ),
            "title": instance.title,
            "publication_status": (
                edition.publication_status if edition else None
            ),
        }
