from getpass import getpass

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.models import Organization, Membership
from core.audit import record


class Command(BaseCommand):
    help = "First-time setup: create the company, the first admin account and its membership."

    def add_arguments(self, parser):
        parser.add_argument("organization", help="Company name, e.g. Acme")
        parser.add_argument("username", help="Username for the first admin")
        parser.add_argument("email", help="Email for the first admin")

    def ask_password(self, username, email):
        password = getpass("Password: ")
        if password != getpass("Password again: "):
            raise CommandError("The passwords don't match.")
        try:
            validate_password(password, user=User(username=username, email=email))
        except ValidationError as error:
            raise CommandError(" ".join(error.messages))
        return password

    def handle(self, *args, **options):
        organization_name = options["organization"]
        username = options["username"]
        email = options["email"]
        if User.objects.filter(is_superuser=True).exists():
            raise CommandError("AccessDesk is already set up. Use the admin site to add people.")
        password = self.ask_password(username, email)
        with transaction.atomic():
            organization = Organization.objects.create(name=organization_name)
            user = User.objects.create_superuser(username=username, email=email, password=password)
            Membership.objects.create(user=user, organization=organization, role=Membership.Role.ADMIN)
            record(user, f"set up AccessDesk for {organization.name}", organization)
        self.stdout.write(f"Done. Log in as {username}.")