from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny

from .models import Author, Category
from .serializers import AuthorSerializer, CategorySerializer


class AuthorListView(ListAPIView):
    """
    نمایش فهرست نویسندگان برای استفاده در فرانت‌اند.
    """

    serializer_class = AuthorSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Author.objects.order_by("name")


class CategoryListView(ListAPIView):
    """
    نمایش فهرست دسته‌بندی‌ها برای استفاده در فرانت‌اند.
    """

    serializer_class = CategorySerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Category.objects.order_by("name")