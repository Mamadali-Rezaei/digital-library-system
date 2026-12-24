from django.urls import path

from .views import AuthorListView, CategoryListView


urlpatterns = [
    path("authors/", AuthorListView.as_view(), name="author-list"),
    path("categories/", CategoryListView.as_view(), name="category-list"),
]