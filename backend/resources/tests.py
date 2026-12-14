from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from accounts.models import Role, User
from .models import Resource


@override_settings(STORAGES={"default": {"BACKEND": "django.core.files.storage.InMemoryStorage"}})
class CatalogTests(APITestCase):
    url = '/api/resources/'

    def login(self, code):
        role = Role.objects.create(name=code, code=code)
        self.client.force_authenticate(User.objects.create(username=code, email=code+'@test.org', role=role))

    def upload(self, name='book.pdf', content=b'%PDF-1.7\n%%EOF', **data):
        payload = dict(title='کتاب', author='مریم', category='هنر', language='fa',
                       access_policy='PUBLIC', publication_status='PUBLISHED',
                       file=SimpleUploadedFile(name, content))
        return self.client.post(self.url, {**payload, **data}, format='multipart')

    def test_guest_catalog(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['results'], [])

    def test_role_and_fingerprint(self):
        self.login('NORMAL_USER')
        self.assertEqual(self.upload().status_code, 403)
        self.login('LIBRARIAN')
        self.assertEqual(self.upload(isbn='').status_code, 201)
        self.assertEqual(self.upload('renamed.pdf').status_code, 409)
        self.assertEqual(Resource.objects.count(), 1)
        self.client.force_authenticate(None)
        item = self.client.get(self.url).data['results'][0]
        self.assertEqual(item['format'], 'PDF')
        self.assertIsNone(item['cover_image'])
        self.assertNotIn('file', item)

    def test_validation(self):
        self.login('SYSTEM_ADMIN')
        for fields in [dict(name='x.txt'), dict(content=b'not pdf'), dict(name='x.epub'),
                       dict(publication_year=1402), dict(access_policy='SUBSCRIPTION')]:
            self.assertEqual(self.upload(**fields).status_code, 400)
        self.assertFalse(Resource.objects.exists())

    def test_visibility_and_pagination(self):
        self.login('SYSTEM_ADMIN')
        for i in range(10):
            self.assertEqual(self.upload(content=f'%PDF-1.4 {i} %%EOF'.encode(),
                                         access_policy='REGISTERED').status_code, 201)
        self.assertEqual(self.client.get(self.url+'?page=2').data['count'], 10)
        self.assertEqual(self.upload(publication_status='DRAFT').status_code, 201)
        self.assertEqual(self.client.get(self.url).data['count'], 10)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url).data['count'], 0)
