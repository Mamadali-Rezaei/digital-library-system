from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Role
from resources.models import Edition, Resource


User = get_user_model()


class ResourceListAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("resource-list-create")

        self.librarian = self.create_user("LIBRARIAN")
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

    def create_edition(
        self,
        title,
        access_policy=Edition.AccessPolicy.PUBLIC,
        publication_status=Edition.PublicationStatus.PUBLISHED,
        resource_deleted=False,
        edition_deleted=False,
    ):
        resource = Resource.objects.create(
            title=title,
            created_by=self.librarian,
            is_deleted=resource_deleted,
        )

        edition = Edition.objects.create(
            resource=resource,
            access_policy=access_policy,
            publication_status=publication_status,
            is_deleted=edition_deleted,
        )

        return edition

    def get_as(self, user=None, params=None):
        if user is not None:
            self.client.force_authenticate(user=user)
        else:
            self.client.force_authenticate(user=None)

        return self.client.get(self.url, params or {})

    # --------------------------------------------------
    # 1. Access policy tests
    # --------------------------------------------------

    def test_guest_can_see_only_public_editions(self):
        public_edition = self.create_edition(
            "Public Resource",
            Edition.AccessPolicy.PUBLIC,
        )

        self.create_edition(
            "Registered Resource",
            Edition.AccessPolicy.REGISTERED,
        )

        self.create_edition(
            "Subscription Resource",
            Edition.AccessPolicy.SUBSCRIPTION,
        )

        self.create_edition(
            "Confidential Resource",
            Edition.AccessPolicy.CONFIDENTIAL,
        )

        response = self.get_as()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = [
            item["edition_id"]
            for item in response.data["results"]
        ]

        self.assertEqual(returned_ids, [public_edition.pk])

    def test_authenticated_user_can_see_public_and_registered_editions(self):
        public_edition = self.create_edition(
            "Public Resource",
            Edition.AccessPolicy.PUBLIC,
        )

        registered_edition = self.create_edition(
            "Registered Resource",
            Edition.AccessPolicy.REGISTERED,
        )

        self.create_edition(
            "Subscription Resource",
            Edition.AccessPolicy.SUBSCRIPTION,
        )

        self.create_edition(
            "Confidential Resource",
            Edition.AccessPolicy.CONFIDENTIAL,
        )

        response = self.get_as(self.normal_user)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = {
            item["edition_id"]
            for item in response.data["results"]
        }

        self.assertEqual(
            returned_ids,
            {public_edition.pk, registered_edition.pk},
        )

    # --------------------------------------------------
    # 2. Publication and deletion tests
    # --------------------------------------------------

    def test_draft_editions_are_not_visible(self):
        published_edition = self.create_edition(
            "Published Resource",
            publication_status=Edition.PublicationStatus.PUBLISHED,
        )

        self.create_edition(
            "Draft Resource",
            publication_status=Edition.PublicationStatus.DRAFT,
        )

        response = self.get_as()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = [
            item["edition_id"]
            for item in response.data["results"]
        ]

        self.assertEqual(returned_ids, [published_edition.pk])

    def test_deleted_editions_and_resources_are_not_visible(self):
        visible_edition = self.create_edition("Visible Resource")

        self.create_edition(
            "Deleted Edition Resource",
            edition_deleted=True,
        )

        self.create_edition(
            "Deleted Resource",
            resource_deleted=True,
        )

        response = self.get_as()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = [
            item["edition_id"]
            for item in response.data["results"]
        ]

        self.assertEqual(returned_ids, [visible_edition.pk])

    # --------------------------------------------------
    # 3. Pagination tests
    # --------------------------------------------------

    def test_default_pagination_page_size_is_eight(self):
        for index in range(10):
            self.create_edition(f"Resource {index}")

        response = self.get_as()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(response.data["count"], 10)
        self.assertEqual(len(response.data["results"]), 8)
        self.assertIsNotNone(response.data["next"])

    def test_custom_page_size_is_respected(self):
        for index in range(7):
            self.create_edition(f"Resource {index}")

        response = self.get_as(params={"page_size": 3})

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(response.data["count"], 7)
        self.assertEqual(len(response.data["results"]), 3)
        self.assertIsNotNone(response.data["next"])

    def test_page_size_cannot_exceed_fifty(self):
        for index in range(55):
            self.create_edition(f"Resource {index}")

        response = self.get_as(params={"page_size": 100})

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(response.data["count"], 55)
        self.assertEqual(len(response.data["results"]), 50)

    # --------------------------------------------------
    # 4. Ordering test
    # --------------------------------------------------

    def test_editions_are_ordered_by_id_descending(self):
        first = self.create_edition("First Resource")
        second = self.create_edition("Second Resource")
        third = self.create_edition("Third Resource")

        response = self.get_as()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_ids = [
            item["edition_id"]
            for item in response.data["results"]
        ]

        self.assertEqual(
            returned_ids,
            [third.pk, second.pk, first.pk],
        )