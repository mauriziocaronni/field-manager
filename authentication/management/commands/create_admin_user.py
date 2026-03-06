from django.core.management.base import BaseCommand
from authentication.models import User


class Command(BaseCommand):
    help = 'Create an administrator user'

    def add_arguments(self, parser):
        parser.add_argument('--email', default='admin@fieldmanager.io')
        parser.add_argument('--password', default='Admin1234!')
        parser.add_argument('--first-name', default='Admin')
        parser.add_argument('--last-name', default='User')

    def handle(self, *args, **options):
        email = options['email']
        if User.objects.using('app').filter(email=email).exists():
            self.stdout.write(self.style.WARNING(f'User {email} already exists.'))
            return
        user = User.objects.db_manager('app').create_superuser(
            email=email,
            password=options['password'],
            first_name=options['first_name'],
            last_name=options['last_name'],
        )
        self.stdout.write(self.style.SUCCESS(f'Admin user created: {user.email}'))
