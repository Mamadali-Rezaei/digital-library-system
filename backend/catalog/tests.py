from rest_framework import status
from rest_framework.test import APITestCase

from .models import Author, Category


class AuthorListAPITests(APITestCase):

    def setUp(self):
        Author.objects.create(name="Zahra")
        Author.objects.create(name="Ali")

    def test_guest_can_list_authors(self):
        response = self.client.get("/api/authors/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(
            [item["name"] for item in response.data],
            ["Ali", "Zahra"],
        )

    def test_author_response_contains_expected_fields(self):
        response = self.client.get("/api/authors/")

        self.assertEqual(
            set(response.data[0].keys()),
            {"id", "name"},
        )


class CategoryListAPITests(APITestCase):

    def setUp(self):
        parent = Category.objects.create(name="Programming")
        Category.objects.create(
            name="Python",
            parent_category=parent,
        )

    def test_guest_can_list_categories(self):
        response = self.client.get("/api/categories/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_category_response_contains_parent_category(self):
        response = self.client.get("/api/categories/")

        self.assertEqual(
            set(response.data[0].keys()),
            {"id", "name", "parent_category"},
        )

        python_category = next(
            item for item in response.data
            if item["name"] == "Python"
        )

        self.assertIsNotNone(python_category["parent_category"])