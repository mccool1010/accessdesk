import json

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from core.audit import record
from core.google import scan
from core.models import Organization


class Command(BaseCommand):
    help = "Scan Google Workspace users and the apps they allowed into their accounts."

    def add_arguments(self, parser):
        parser.add_argument("organization", help="AccessDesk organization name, e.g. samson")
        parser.add_argument("username", help="Who is running the scan (for the audit log)")
        parser.add_argument("--fake-data", help="Path to a JSON file with fake Google data (demo/testing)")

    def handle(self, *args, **options):
        try:
            organization = Organization.objects.get(name=options["organization"])
            user = User.objects.get(username=options["username"])
        except (Organization.DoesNotExist, User.DoesNotExist) as error:
            raise CommandError(f"Not found: {error}")

        if not options["fake_data"]:
            raise CommandError(
                "The real Google connection (service account, read-only scopes) is not set up yet. "
                "Use --fake-data demo/google_fake.json for now."
            )
        with open(options["fake_data"], encoding="utf-8") as file:
            data = json.load(file)
        users = data["users"]
        tokens_for = lambda email: data["tokens"].get(email, [])

        people, apps, removed = scan(organization, users, tokens_for)
        for label in removed:
            record(user, f"Google app removed: {label}", organization)
        record(user, f"scanned Google (fake data): {people} people, {apps} app grants", organization)
        self.stdout.write(f"Saved {people} people, {apps} app grants, {len(removed)} removed")
