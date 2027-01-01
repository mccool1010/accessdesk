import os

import requests
from django.core.management.base import BaseCommand, CommandError
from core.models import Organization
from django.contrib.auth.models import User
from core.github import fetch_installations, save_installations, mark_removed
from core.audit import record


class Command(BaseCommand):
    help = "Scan a GitHub organization and save its installed apps."

    def add_arguments(self, parser):
        parser.add_argument("organization", help="AccessDesk organization name, e.g. samson")
        parser.add_argument("username", help="Who is running the scan (for the audit log)")

    def handle(self, *args, **options):
        organization_name = options["organization"]
        username = options["username"]
        try:
            organization = Organization.objects.get(name=organization_name)
            user = User.objects.get(username=username)
        except (Organization.DoesNotExist, User.DoesNotExist) as error:
            raise CommandError(f"Not found: {error}")
        token = os.environ.get("GITHUB_TOKEN")
        github_org = os.environ.get("GITHUB_ORG")
        if not token or not github_org:
            raise CommandError("Set GITHUB_TOKEN and GITHUB_ORG in .env first.")
        try:
            installations = fetch_installations(github_org, token)
        except requests.HTTPError as error:
            raise CommandError(f"GitHub refused the request ({error.response.status_code}). Check the token and GITHUB_ORG.")
        except requests.RequestException:
            raise CommandError("Could not reach GitHub. Check your internet connection and try again.")
        count = save_installations(organization, installations)
        removed = mark_removed(organization, installations)
        for name in removed:
            record(user, f"GitHub app removed: {name}", organization)
        self.stdout.write(f"Saved {count} apps, {len(removed)} removed")
        record(user, f"scanned GitHub: {count} apps found", organization)
