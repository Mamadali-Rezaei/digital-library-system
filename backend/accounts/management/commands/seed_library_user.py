import getpass

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.db.models import Q

from accounts.models import Role, User


ROLES = {'librarian': 'LIBRARIAN', 'manager': 'SYSTEM_ADMIN'}


class Command(BaseCommand):
    help = 'Create a local librarian or manager without changing existing accounts.'

    def add_arguments(self, parser):
        parser.add_argument('account', choices=ROLES)

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('This command is for development only.')

        username = options['account']
        email = f'{username}@example.invalid'
        staff = username == 'manager'
        try:
            role = Role.objects.get(code=ROLES[username])
        except Role.DoesNotExist as exc:
            raise CommandError('Run python manage.py seed_roles first.') from exc

        # Login accepts either identifier, so check both columns for collisions.
        matches = list(User.objects.filter(
            Q(username__iexact=username) | Q(email__iexact=username) |
            Q(username__iexact=email) | Q(email__iexact=email)
        )[:2])
        if matches:
            user = matches[0]
            if (len(matches) == 1 and user.username == username and user.email == email
                    and user.role_id == role.pk and user.is_staff == staff
                    and not user.is_superuser and user.is_active and user.has_usable_password()):
                self.stdout.write(f'{username} already exists. Password unchanged.')
                return
            raise CommandError('Account conflict. No existing user was changed.')

        user = User(username=username, email=email, role=role, first_name=role.name, is_staff=staff)
        try:
            password = getpass.getpass(f'New password for {username}: ')
            if password != getpass.getpass('Confirm password: '):
                raise CommandError('Passwords do not match.')
            validate_password(password, user)
        except EOFError as exc:
            raise CommandError('Run this command in an interactive terminal.') from exc
        except ValidationError as exc:
            raise CommandError(' '.join(exc.messages)) from exc

        user.set_password(password)
        try:
            with transaction.atomic():
                user.save(force_insert=True)
        except IntegrityError as exc:
            raise CommandError('Account creation failed. Check for an existing account.') from exc
        self.stdout.write(self.style.SUCCESS(f'Created {username} ({role.code}).'))
