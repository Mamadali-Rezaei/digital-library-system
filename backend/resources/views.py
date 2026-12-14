from pathlib import Path

from django.db.models import Prefetch
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Edition, FileVersion, Resource, ResourceAuthor
from .serializers import BookUpload


def editor(user):
    return user.is_authenticated and user.role.code in {'SYSTEM_ADMIN', 'LIBRARIAN'}


class CatalogPermission(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or editor(request.user)


def visible_books(user):
    books = Resource.objects.filter(is_deleted=False, resource_type='BOOK', publication_status='PUBLISHED')
    if editor(user):
        return books
    # No subscription entitlement or confidential grant service exists yet.
    return books.filter(access_policy__in=['PUBLIC', 'REGISTERED'] if user.is_authenticated else ['PUBLIC'])


published = Edition.objects.filter(is_deleted=False, publication_status='PUBLISHED').order_by('-library_edition_number')


def metadata(book):
    edition = next(iter(book.published_editions), None)
    current = next(iter(book.current_files), None)
    return {
        'id': book.pk, 'title': book.title, 'description': book.description,
        'authors': [link.author.name for link in book.resource_authors.all()],
        'categories': [c.name for c in book.categories.all()],
        'keywords': [tag.name for tag in book.tags.all()],
        'language': book.language, 'publication_year': book.publication_year,
        'calendar_type': book.calendar_type, 'access_policy': book.access_policy,
        'publishers': [p.name for p in edition.publishers.all()] if edition else [],
        'isbn': edition.isbn if edition else None,
        'edition_number': edition.edition_number if edition else None,
        'printing_number': edition.printing_number if edition else None,
        'format': Path(current.file.name).suffix[1:].upper() if current else None,
        'cover_image': reverse('resource-cover', args=[book.pk]) if edition and edition.cover_image else None,
    }


class BookPages(PageNumberPagination):
    page_size = 8
    template = None


@method_decorator(never_cache, name='dispatch')
class Catalog(APIView):
    permission_classes = [CatalogPermission]
    parser_classes = [MultiPartParser]

    def get(self, request):
        books = visible_books(request.user).order_by('-pk').prefetch_related(
            'categories', 'tags',
            Prefetch('resource_authors', ResourceAuthor.objects.select_related('author').order_by('author_order')),
            Prefetch('editions', published.prefetch_related('publishers'), to_attr='published_editions'),
            Prefetch('file_versions', FileVersion.objects.filter(is_deleted=False, is_current=True),
                     to_attr='current_files'),
        )
        pages = BookPages()
        page = pages.paginate_queryset(books, request)
        return pages.get_paginated_response([metadata(book) for book in page])

    def post(self, request):
        upload = BookUpload(data=request.data)
        upload.is_valid(raise_exception=True)
        book = upload.save(created_by=request.user)
        return Response({'id': book.pk, 'title': book.title}, status=201)


@method_decorator(never_cache, name='dispatch')
class ResourceCover(APIView):
    permission_classes = [CatalogPermission]

    def get(self, request, pk):
        book = get_object_or_404(visible_books(request.user), pk=pk)
        edition = published.filter(resource=book).first()
        if not edition or not edition.cover_image:
            raise Http404
        try:
            return FileResponse(edition.cover_image.open('rb'))
        except FileNotFoundError as exc:
            raise Http404 from exc
