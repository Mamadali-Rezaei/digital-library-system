import secrets
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command, get_commands
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import CommandError
from django.test import override_settings
from rest_framework.test import APITestCase

from .models import Role, User


@override_settings(DEBUG=True, STORAGES={'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'}})
class SeedLibraryUserTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_roles', stdout=StringIO())

    def seed(self, name):
        call_command('seed_library_user', name, stdout=StringIO())

    def test_seed_and_sign_in_with_both_roles(self):
        self.assertIn('seed_library_user', get_commands())
        for name, code in [('librarian', 'LIBRARIAN'), ('manager', 'SYSTEM_ADMIN')]:
            password = secrets.token_urlsafe(24)
            with patch('getpass.getpass', side_effect=[password, password]):
                self.seed(name)
                self.seed(name)  # No password prompt or reset on a second run.
            user = User.objects.get(username=name)
            self.assertFalse(user.is_superuser)
            self.assertEqual(user.is_staff, name == 'manager')
            response = self.client.post('/api/auth/login/', {
                'identifier': name, 'password': password,
            }, format='json')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data['user']['role']['code'], code)
            self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + response.data['tokens']['access'])
            upload = self.client.post('/api/resources/', {
                'title': 'Seed test', 'author': name, 'category': 'Test', 'language': 'en',
                'access_policy': 'PUBLIC', 'publication_status': 'PUBLISHED',
                'file': SimpleUploadedFile('book.pdf', f'%PDF-1.7\n{name}\n%%EOF'.encode()),
            }, format='multipart')
            self.assertEqual(upload.status_code, 201)
            self.client.credentials()

    def test_never_promotes_or_overwrites_existing_users(self):
        user = User.objects.create_user(username='manager', email='other@example.org',
                                        role=Role.objects.get(code='NORMAL_USER'))
        with self.assertRaises(CommandError):
            self.seed('manager')
        user.refresh_from_db()
        self.assertEqual(user.role.code, 'NORMAL_USER')
        self.assertFalse(user.is_staff)

    def test_rejects_mismatch_and_numeric_passwords(self):
        for pair in [(secrets.token_urlsafe(), secrets.token_urlsafe()), (str(secrets.randbits(96)),) * 2]:
            with patch('getpass.getpass', side_effect=pair), self.assertRaises(CommandError):
                self.seed('librarian')
        self.assertFalse(User.objects.exists())

    @override_settings(DEBUG=False)
    def test_disabled_outside_development(self):
        with self.assertRaisesMessage(CommandError, 'development'):
            self.seed('manager')
