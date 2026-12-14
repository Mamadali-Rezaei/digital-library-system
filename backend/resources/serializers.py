import hashlib
import logging
import re
from pathlib import Path
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.exceptions import APIException

from catalog.models import Author, Category, Publisher, Tag
from .models import CalendarType, Edition, FileVersion, Resource, ResourceAuthor


class DuplicateBook(APIException):
    status_code = 409
    default_detail = 'این فایل قبلاً ثبت شده است.'


def valid_book(upload, suffix):
    try:
        if suffix == '.pdf':
            header = upload.read(5)
            upload.seek(max(0, upload.size - 1024))
            return header == b'%PDF-' and b'%%EOF' in upload.read()
        if suffix == '.epub':
            with ZipFile(upload) as archive:
                mime = archive.getinfo('mimetype')
                return (mime.file_size == len(b'application/epub+zip') and
                        mime.compress_type == 0 and archive.read(mime) == b'application/epub+zip' and
                        'META-INF/container.xml' in archive.namelist() and
                        any(n.endswith('.opf') for n in archive.namelist()))
    except (BadZipFile, KeyError, RuntimeError, OSError, ValueError):
        return False
    finally:
        upload.seek(0)
    return False


class BookUpload(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    author = serializers.CharField(max_length=255)
    category = serializers.CharField(max_length=255)
    language = serializers.CharField(max_length=50)
    access_policy = serializers.ChoiceField(choices=Resource.AccessPolicy.choices)
    publication_status = serializers.ChoiceField(choices=Resource.PublicationStatus.choices)
    required_plan_level = serializers.ChoiceField(choices=[1, 2], required=False)
    publication_year = serializers.IntegerField(min_value=1, max_value=32767, required=False)
    calendar_type = serializers.ChoiceField(choices=CalendarType.choices, required=False)
    publisher = serializers.CharField(max_length=255, required=False, allow_blank=True)
    isbn = serializers.CharField(max_length=20, required=False, allow_blank=True)
    keywords = serializers.CharField(required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    edition_number = serializers.IntegerField(min_value=1, max_value=2147483647, required=False)
    printing_number = serializers.IntegerField(min_value=1, max_value=2147483647, required=False)
    file = serializers.FileField()
    cover_image = serializers.ImageField(required=False)

    def validate_file(self, upload):
        suffix = Path(upload.name).suffix.lower()
        if not valid_book(upload, suffix):
            raise serializers.ValidationError('فایل PDF یا EPUB معتبر انتخاب کنید.')
        upload.name = uuid4().hex + suffix
        return upload

    def validate_cover_image(self, image):
        suffix = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp'}.get(image.image.format)
        if not suffix:
            raise serializers.ValidationError('تصویر جلد معتبر نیست.')
        image.name = uuid4().hex + suffix
        return image

    def validate_keywords(self, text):
        tags = [s.strip() for s in re.split('[,،]', text) if s.strip()]
        if any(len(tag) > 100 for tag in tags):
            raise serializers.ValidationError('هر کلیدواژه حداکثر ۱۰۰ نویسه است.')
        return tags

    def validate(self, attrs):
        data = attrs
        if ('publication_year' in data) != ('calendar_type' in data):
            raise serializers.ValidationError({'calendar_type': 'سال و تقویم را با هم وارد کنید.'})
        if (data['access_policy'] == 'SUBSCRIPTION') != ('required_plan_level' in data):
            raise serializers.ValidationError({'required_plan_level': 'سطح طرح فقط برای منبع اشتراکی الزامی است.'})
        return data

    def create(self, validated_data):
        data = validated_data.copy()
        upload = data.pop('file')
        digest = hashlib.file_digest(upload.file, 'sha256').hexdigest()
        upload.seek(0)
        versions = FileVersion.objects.filter(file_hash=digest)
        if versions.exists():
            raise DuplicateBook()
        written = []
        try:
            with transaction.atomic():
                book = self.create_metadata(data, written)
                version = FileVersion(resource=book, file_hash=digest, version_number=1,
                                      created_by=book.created_by, is_current=True,
                                      processing_status=FileVersion.ProcessingStatus.COMPLETED)
                version.file.save(upload.name, upload, save=False)
                written.append(version.file)
                version.save()
                return book
        except Exception as exc:
            # Database rollbacks do not roll back storage writes.
            for field in written:
                try:
                    field.storage.delete(field.name)
                except OSError:
                    logging.getLogger(__name__).exception('Failed to clean up aborted upload')
            if isinstance(exc, IntegrityError) and versions.exists():
                raise DuplicateBook() from exc
            raise

    @staticmethod
    def create_metadata(data, written):
        author = data.pop('author')
        category = data.pop('category')
        publisher = data.pop('publisher', '')
        keywords = data.pop('keywords', [])
        cover = data.pop('cover_image', None)
        edition_fields = {key: data.pop(key) for key in ('isbn', 'edition_number', 'printing_number') if key in data}
        book = Resource.objects.create(**data)
        author_record = Author.objects.filter(name=author).first() or Author.objects.create(name=author)
        ResourceAuthor.objects.create(resource=book, author=author_record, author_order=1)
        root, _ = Category.objects.get_or_create(parent_category=None, name__iexact=category,
                                                  defaults={'name': category})
        book.categories.add(root)
        for keyword in keywords:
            tag, _ = Tag.objects.get_or_create(name__iexact=keyword, defaults={'name': keyword})
            book.tags.add(tag)
        edition = Edition(resource=book, publication_status=book.publication_status,
                          publication_year=book.publication_year, calendar_type=book.calendar_type,
                          **edition_fields)
        if cover:
            edition.cover_image.save(cover.name, cover, save=False)
            written.append(edition.cover_image)
        edition.save()
        if publisher:
            edition.publishers.add(Publisher.objects.filter(name=publisher).first() or
                                   Publisher.objects.create(name=publisher))
        return book
