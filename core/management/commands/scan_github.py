import os
from django.core.management.base import BaseCommand
from core.models import Organization
from django.contrib.auth.models import User
from core.github import fetch_installations, save_installations ,  mark_removed
from  core.audit import record 


class Command(BaseCommand):
    help = "Scan a GitHub organization and save its installed apps."

    def add_arguments(self, parser):
        parser.add_argument("organization", help="AccessDesk organization name, e.g. samson")
        parser.add_argument("username", help="Who is running the scan (for the audit log)")

    def handle(self, *args, **options):
        organization_name = options["organization"]
        username = options["username"]
        organization = Organization.objects.get(name=organization_name)
        user = User.objects.get(username=username)
        token = os.environ["GITHUB_TOKEN"]
        github_org = os.environ["GITHUB_ORG"]
        installations = fetch_installations(github_org, token)
        count = save_installations(organization, installations)
        removed = mark_removed(organization,installations)
        for name in removed:
            record(user,f"GitHub app removed: {name}",organization)
        self.stdout.write(f"Saved {count} apps, {len(removed)} removed")
        record(user, f"scanned GitHub: {count} apps found", organization)
       
