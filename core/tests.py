from django.test import TestCase, TransactionTestCase, Client
from django.urls import reverse
from .models import Organization, Employee, ConnectedApp, AccessGrant, Membership, AuditLog, AuditChainHead
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.core.exceptions import ValidationError
from .audit import record, verify_chain
from unittest.mock import patch
from .github import fetch_installations, save_installations, installation_settings_url, mark_removed
from .risk import risk_level
from django.core.management import call_command
from io import StringIO
import requests


class HelloPageTests(TestCase):
    def setUp(self):
        self.member = User.objects.create_user(username="sanon", password="whdj12345")
        self.client.force_login(self.member)

    def test_hello_page_loads(self):
        response = self.client.get(reverse("hello"))
        self.assertEqual(response.status_code, 200)
    def test_hello_hides_other_organizations(self):
        Organization.objects.create(name="samson")
        sensei = Organization.objects.create(name="sensei")
        Membership.objects.create(user=self.member, organization=sensei)
        response = self.client.get(reverse("hello"))
        self.assertNotContains(response, "samson")


class AddOrganizationTests(TestCase):
    def setUp(self):
        member = User.objects.create_superuser(username="sanon", password="whdj12345")
        self.client.force_login(member)

    def test_valid_organization(self):
        response = self.client.post(reverse( "add_organization"),{"name":"sanon"})
        self.assertEqual(Organization.objects.count(),1)
        self.assertRedirects(response, reverse("hello"))
        self.assertEqual(AuditLog.objects.count(), 1)
        self.assertEqual(AuditLog.objects.first().action, "created organization sanon")
        self.assertEqual(AuditLog.objects.first().actor_name, "sanon")

    def test_duplicate_name_is_rejected(self):
        Organization.objects.create(name="sanon")
        response = self.client.post(reverse("add_organization"), {"name": "sanon"})
        self.assertEqual(Organization.objects.count(), 1)
        self.assertEqual(response.status_code, 200)

    def test_same_name_with_different_capitals_is_rejected(self):
        Organization.objects.create(name="sanon")
        response = self.client.post(reverse("add_organization"), {"name": "SANON"})
        self.assertEqual(Organization.objects.count(), 1)
        self.assertContains(response, "An organization with this name already exists.")

    def test_post_without_csrf_token_is_blocked(self):
        strict_client = Client(enforce_csrf_checks=True)
        response = strict_client.post(reverse("add_organization"), {"name": "sanon"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Organization.objects.count(), 0)
    def test_stranger_cannot_add_organization(self):
     self.client.logout()
     response = self.client.post(reverse( "add_organization"),{"name":"sanon"})
     self.assertEqual(response.status_code, 302)
     self.assertEqual(Organization.objects.count(), 0)
    def test_normal_user_cannot_add_organization(self):
        member = User.objects.create_user(username="brad", password="31dj12345")
        self.client.force_login(member)
        response = self.client.post(reverse("add_organization"), {"name": "viewer-org"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Organization.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)


class OrganizationListAPITests(TestCase):

    def test_logged_out_user_is_blocked(self):
        response = self.client.get(reverse("organization_list_api"))
        self.assertEqual(response.status_code, 403)

    def test_logged_in_user_sees_organizations(self):
        organization = Organization.objects.create(name="sanon")
        user = User.objects.create_user(username="sanon", password="pass12345")
        Membership.objects.create(user=user, organization=organization)
        self.client.force_login(user)
        response = self.client.get(reverse("organization_list_api"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["name"], "sanon")
    def test_user_only_sees_own_organization(self):
     samson  = Organization.objects.create(name="samson")
     Organization.objects.create(name="sensei")
     dana = User.objects.create_user(username="dana", password="test112334")
     Membership.objects.create(user=dana, organization=samson)
     self.client.force_login(dana)
     response = self.client.get(reverse("organization_list_api"))
     names = [org["name"] for org in response.json()]
     self.assertEqual(names, ["samson"])


class EmployeeTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="samson")
        Employee.objects.create(organization=self.organization, name="alice")

    def test_same_email_in_capitals_is_rejected(self):
        with self.assertRaises(IntegrityError):
            Employee.objects.create(organization=self.organization, name="alice", email="alice@samson.com")
            Employee.objects.create(organization=self.organization, name="alice", email="Alice@Samson.com")

    def test_organization_with_employees_cannot_be_deleted(self):
        with self.assertRaises(ProtectedError):
            self.organization.delete()


class ConnectedAppTests(TestCase):
    def setUp(self):
        self.samson = Organization.objects.create(name="samson")
        self.sensei = Organization.objects.create(name="sensei")
        self.bob = Employee.objects.create(organization=self.sensei, name="bob", email="bob@sensei.com")

    def test_owner_from_other_organization_is_rejected(self):
        app = ConnectedApp(organization=self.samson, owner=self.bob, name="Notion AI", provider="google")
        with self.assertRaises(ValidationError):
            app.full_clean()


class AccessGrantTests(TestCase):
    def setUp(self):
                self.samson = Organization.objects.create(name="samson")
                self.alice = Employee.objects.create(organization=self.samson, name="alice", email="alice@samson.com")
                self.app = ConnectedApp.objects.create(organization=self.samson, owner=self.alice, name="Notion AI", provider="google")
                AccessGrant.objects.create(app=self.app, scope="https://www.googleapis.com/auth/gmail.readonly")

    def test_same_scope_twice_is_rejected(self):
        with self.assertRaises(IntegrityError):
            AccessGrant.objects.create(app=self.app, scope="https://www.googleapis.com/auth/gmail.readonly")

    def test_deleting_app_deletes_its_grants(self):
        self.app.delete()
        self.assertEqual(AccessGrant.objects.count(), 0)


class MembershipTests(TestCase):
    def setUp(self):
        self.samson = Organization.objects.create(name="samson")
        self.sensei = Organization.objects.create(name="sensei")
        self.dana = User.objects.create_user(username="dana", password="test12345")
        self.membership = Membership.objects.create(user=self.dana, organization=self.samson)

    def test_new_member_starts_as_viewer(self):
                self.assertEqual(self.membership.role, Membership.Role.VIEWER)

    def test_one_login_cannot_join_two_organizations(self):
        with self.assertRaises(IntegrityError):
            Membership.objects.create(user=self.dana, organization=self.sensei)


class AuditChainTests(TestCase):
    def setUp(self):
        self.dana = User.objects.create_user(username="dana", password="test12345")
        record(self.dana, "created samson")
        record(self.dana, "added alice")
        record(self.dana, "revoked Gmail access")

    def test_untouched_log_passes(self):
        self.assertTrue(verify_chain())

    def test_entries_are_linked(self):
        first, second, third = AuditLog.objects.order_by("id")
        self.assertEqual(first.prev_hash, "")
        self.assertEqual(second.prev_hash, first.hash)
        self.assertEqual(third.prev_hash, second.hash)

    def test_edited_entry_is_detected(self):
        first = AuditLog.objects.order_by("id").first()
        AuditLog.objects.filter(id=first.id).update(action="did nothing")
        self.assertFalse(verify_chain())

    def test_deleted_entry_is_detected(self):
        middle = AuditLog.objects.order_by("id")[1]
        middle.delete()
        self.assertFalse(verify_chain())

    def test_deleting_the_newest_entry_is_detected(self):
        AuditLog.objects.order_by("id").last().delete()
        self.assertFalse(verify_chain())

    def test_head_always_points_to_newest_entry(self):
        newest = AuditLog.objects.order_by("id").last()
        self.assertEqual(AuditChainHead.objects.get(pk=1).last_hash, newest.hash)
        self.assertEqual(AuditChainHead.objects.count(), 1)

    def test_record_recreates_missing_head(self):
        AuditChainHead.objects.all().delete()
        AuditLog.objects.all().delete()
        record(self.dana, "fresh start")
        self.assertTrue(verify_chain())


class GitHubFetchTests(TestCase):
    @patch("core.github.requests.get")
    def test_returns_installations_and_sends_token(self, fake_get):
        fake_get.return_value.json.return_value = {
            "installations": [{"id": 12345, "app_slug": "renovate", "permissions": {"contents": "write"}}]
        }
        apps = fetch_installations("test-org", "fake-token")
        self.assertEqual(apps[0]["app_slug"], "renovate")
        called_url = fake_get.call_args.args[0]
        called_headers = fake_get.call_args.kwargs["headers"]
        self.assertEqual(called_url, "https://api.github.com/orgs/test-org/installations")
        self.assertEqual(called_headers["Authorization"], "Bearer fake-token")
        self.assertEqual(fake_get.call_args.kwargs["timeout"], 10)

    @patch("core.github.requests.get")
    def test_github_error_is_not_ignored(self, fake_get):
        fake_get.return_value.raise_for_status.side_effect = Exception("401 Unauthorized")
        with self.assertRaises(Exception):
            fetch_installations("test-org", "wrong-token")


class GitHubSaveTests(TestCase):
    def setUp(self):
        self.samson = Organization.objects.create(name="samson")
        self.installations = [
            {"id": 12345, "app_slug": "renovate", "permissions": {"contents": "write", "members": "read"}},
        ]

    def test_saves_app_and_its_permissions(self):
        save_installations(self.samson, self.installations)
        app = ConnectedApp.objects.get(name="renovate")
        self.assertEqual(app.provider, "github")
        self.assertEqual(app.organization, self.samson)
        self.assertIsNone(app.owner)
        self.assertEqual(app.installation_id, 12345)
        scopes = sorted(grant.scope for grant in AccessGrant.objects.filter(app=app))
        self.assertEqual(scopes, ["contents:write", "members:read"])

    def test_scanning_twice_makes_no_duplicates(self):
        save_installations(self.samson, self.installations)
        save_installations(self.samson, self.installations)
        self.assertEqual(ConnectedApp.objects.count(), 1)
        self.assertEqual(AccessGrant.objects.count(), 2)


class RiskLevelTests(TestCase):
    def test_dangerous_write_is_high(self):
        self.assertEqual(risk_level(["metadata:read", "contents:write"]), "high")

    def test_other_write_is_medium(self):
        self.assertEqual(risk_level(["issues:write"]), "medium")

    def test_read_only_is_low(self):
        self.assertEqual(risk_level(["metadata:read"]), "low")

    def test_no_scopes_is_low(self):
        self.assertEqual(risk_level([]), "low")


class AppsListPageTests(TestCase):
    def setUp(self):
        self.samson = Organization.objects.create(name="samson")
        self.sensei = Organization.objects.create(name="sensei")
        self.member = User.objects.create_user(username="brad", password="whdj12345")
        Membership.objects.create(user=self.member, organization=self.samson)
        alice = Employee.objects.create(organization=self.samson, name="alice", email="alice@samson.test")
        notion = ConnectedApp.objects.create(organization=self.samson, owner=alice, name="Notion", provider="google")
        AccessGrant.objects.create(app=notion, scope="metadata:read")
        renovate = ConnectedApp.objects.create(organization=self.samson, name="renovate", provider="github")
        AccessGrant.objects.create(app=renovate, scope="contents:write")
        ConnectedApp.objects.create(organization=self.sensei, name="secret-sensei-app", provider="github")
        self.client.force_login(self.member)

    def test_logged_out_is_sent_to_login(self):
        self.client.logout()
        response = self.client.get(reverse("apps_list"))
        self.assertEqual(response.status_code, 302)

    def test_shows_own_organization_apps(self):
        response = self.client.get(reverse("apps_list"))
        self.assertContains(response, "Notion")
        self.assertContains(response, "renovate")

    def test_hides_other_organization_apps(self):
        response = self.client.get(reverse("apps_list"))
        self.assertNotContains(response, "secret-sensei-app")

    def test_user_without_membership_sees_nothing(self):
        stranger = User.objects.create_user(username="stranger", password="whdj12345")
        self.client.force_login(stranger)
        response = self.client.get(reverse("apps_list"))
        self.assertNotContains(response, "Notion")
        self.assertContains(response, "No apps found yet.")

    def test_shows_risk_and_missing_owner(self):
        response = self.client.get(reverse("apps_list"))
        self.assertContains(response, "Risk: high")
        self.assertContains(response, "Risk: low")
        self.assertContains(response, "No owner")
        self.assertContains(response, "alice")


class ScanGitHubCommandTests(TestCase):
    def setUp(self):
        self.samson = Organization.objects.create(name="samson")
        self.admin = User.objects.create_user(username="sanon", password="whdj12345")

    @patch.dict("os.environ", {"GITHUB_TOKEN": "fake-token", "GITHUB_ORG": "fake-org"})
    @patch("core.management.commands.scan_github.fetch_installations")
    def test_scan_saves_apps_and_records_audit(self, fake_fetch):
        fake_fetch.return_value = [
            {"id": 12345, "app_slug": "renovate", "permissions": {"contents": "write"}},
        ]
        call_command("scan_github", "samson", "sanon")
        fake_fetch.assert_called_once_with("fake-org", "fake-token")
        self.assertTrue(ConnectedApp.objects.filter(organization=self.samson, name="renovate").exists())
        entry = AuditLog.objects.get()
        self.assertEqual(entry.actor_name, "sanon")
        self.assertEqual(entry.organization, self.samson)
        self.assertIn("scanned GitHub", entry.action)
        self.assertTrue(verify_chain())


class RemoveLinkTests(TestCase):
    def test_link_is_built_from_org_and_number(self):
        url = installation_settings_url("my-org", 42)
        self.assertEqual(url, "https://github.com/organizations/my-org/settings/installations/42")

    def test_no_number_means_no_link(self):
        self.assertIsNone(installation_settings_url("my-org", None))

    @patch.dict("os.environ", {"GITHUB_ORG": "my-org"})
    def test_apps_page_shows_link_only_for_github_app(self):
        samson = Organization.objects.create(name="samson")
        member = User.objects.create_user(username="brad", password="whdj12345")
        Membership.objects.create(user=member, organization=samson)
        ConnectedApp.objects.create(organization=samson, name="renovate", provider="github", installation_id=42)
        ConnectedApp.objects.create(organization=samson, name="Notion", provider="google")
        self.client.force_login(member)
        response = self.client.get(reverse("apps_list"))
        self.assertContains(response, 'href="https://github.com/organizations/my-org/settings/installations/42"')
        self.assertContains(response, 'rel="noopener noreferrer"')
        self.assertContains(response, "Remove on GitHub", count=1)


class MarkRemovedTests(TestCase):
    def setUp(self):
        self.samson = Organization.objects.create(name="samson")
        self.sensei = Organization.objects.create(name="sensei")
        self.renovate = ConnectedApp.objects.create(organization=self.samson, name="renovate", provider="github")
        self.mend = ConnectedApp.objects.create(organization=self.samson, name="mend", provider="github")

    def test_app_missing_from_github_is_marked_removed(self):
        names = mark_removed(self.samson, [{"id": 1, "app_slug": "mend", "permissions": {}}])
        self.assertEqual(names, ["renovate"])
        self.renovate.refresh_from_db()
        self.mend.refresh_from_db()
        self.assertIsNotNone(self.renovate.removed_at)
        self.assertIsNone(self.mend.removed_at)

    def test_other_company_and_google_apps_are_untouched(self):
        other = ConnectedApp.objects.create(organization=self.sensei, name="sensei-app", provider="github")
        google = ConnectedApp.objects.create(organization=self.samson, name="Notion", provider="google")
        mark_removed(self.samson, [])
        other.refresh_from_db()
        google.refresh_from_db()
        self.assertIsNone(other.removed_at)
        self.assertIsNone(google.removed_at)

    def test_already_removed_app_is_not_reported_again(self):
        mark_removed(self.samson, [])
        self.assertEqual(mark_removed(self.samson, []), [])

    def test_reinstalled_app_is_no_longer_removed(self):
        mark_removed(self.samson, [])
        save_installations(self.samson, [{"id": 7, "app_slug": "renovate", "permissions": {}}])
        self.renovate.refresh_from_db()
        self.assertIsNone(self.renovate.removed_at)


class ScanRemovalCommandTests(TestCase):
    @patch.dict("os.environ", {"GITHUB_TOKEN": "fake-token", "GITHUB_ORG": "fake-org"})
    @patch("core.management.commands.scan_github.fetch_installations")
    def test_scan_logs_each_removed_app(self, fake_fetch):
        samson = Organization.objects.create(name="samson")
        User.objects.create_user(username="sanon", password="whdj12345")
        ConnectedApp.objects.create(organization=samson, name="renovate", provider="github")
        fake_fetch.return_value = []
        call_command("scan_github", "samson", "sanon")
        actions = list(AuditLog.objects.order_by("id").values_list("action", flat=True))
        self.assertIn("GitHub app removed: renovate", actions)
        self.assertTrue(verify_chain())

    def test_page_shows_removed_without_link(self):
        samson = Organization.objects.create(name="samson")
        member = User.objects.create_user(username="brad", password="whdj12345")
        Membership.objects.create(user=member, organization=samson)
        app = ConnectedApp.objects.create(organization=samson, name="renovate", provider="github", installation_id=42)
        AccessGrant.objects.create(app=app, scope="contents:write")
        mark_removed(samson, [])
        self.client.force_login(member)
        response = self.client.get(reverse("apps_list"))
        self.assertContains(response, "Removed on GitHub")
        self.assertContains(response, "access removed (was high)")
        self.assertNotContains(response, "Remove on GitHub ↗")
        self.assertNotContains(response, "needs review")


from core import google as gscan
from django.core.management.base import CommandError
from pathlib import Path

G = "https://www.googleapis.com/auth/"
FAKE_FILE = str(Path(__file__).resolve().parent.parent / "demo" / "google_fake.json")


class GoogleRiskTests(TestCase):
    def test_reading_all_email_is_high(self):
        self.assertEqual(risk_level([G + "gmail.readonly", "openid"]), "high")

    def test_admin_scopes_are_high(self):
        self.assertEqual(risk_level([G + "admin.directory.user"]), "high")

    def test_calendar_is_medium(self):
        self.assertEqual(risk_level([G + "calendar"]), "medium")

    def test_login_only_is_low(self):
        self.assertEqual(risk_level(["openid", "email", G + "userinfo.profile"]), "low")

    def test_unknown_google_scope_is_not_low(self):
        self.assertEqual(risk_level([G + "brand.new.scope"]), "medium")


class GoogleFetchTests(TestCase):
    @patch("core.google.requests.get")
    def test_fetch_users_follows_every_page(self, fake_get):
        page1 = {"users": [{"primaryEmail": "a@x.test"}], "nextPageToken": "p2"}
        page2 = {"users": [{"primaryEmail": "b@x.test"}]}
        fake_get.return_value.json.side_effect = [page1, page2]
        users = gscan.fetch_users("fake-token")
        self.assertEqual([u["primaryEmail"] for u in users], ["a@x.test", "b@x.test"])
        first, second = fake_get.call_args_list
        self.assertEqual(first.kwargs["headers"], {"Authorization": "Bearer fake-token"})
        self.assertEqual(first.kwargs["timeout"], 10)
        self.assertEqual(second.kwargs["params"]["pageToken"], "p2")

    @patch("core.google.requests.get")
    def test_fetch_tokens_uses_user_url_and_checks_errors(self, fake_get):
        fake_get.return_value.json.return_value = {}
        self.assertEqual(gscan.fetch_tokens("a@x.test", "fake-token"), [])
        self.assertIn("/users/a@x.test/tokens", fake_get.call_args.args[0])
        fake_get.return_value.raise_for_status.assert_called_once()


class GoogleSaveTests(TestCase):
    def setUp(self):
        self.samson = Organization.objects.create(name="samson")
        self.sensei = Organization.objects.create(name="sensei")

    def test_users_become_employees_matched_case_insensitively(self):
        existing = Employee.objects.create(organization=self.samson, name="old", email="Alice@X.test")
        gscan.save_users(self.samson, [
            {"primaryEmail": "alice@x.test", "name": {"fullName": "Alice Rao"}, "suspended": True},
            {"primaryEmail": "", "name": {"fullName": "No Email"}},
        ])
        self.assertEqual(Employee.objects.filter(organization=self.samson).count(), 1)
        existing.refresh_from_db()
        self.assertEqual(existing.name, "Alice Rao")
        self.assertFalse(existing.is_active)

    def test_same_email_in_other_company_is_a_different_employee(self):
        Employee.objects.create(organization=self.sensei, name="alice", email="alice@x.test")
        gscan.save_users(self.samson, [{"primaryEmail": "alice@x.test", "name": {"fullName": "Alice"}}])
        self.assertEqual(Employee.objects.filter(email__iexact="alice@x.test").count(), 2)

    def test_tokens_saved_per_person_without_duplicates(self):
        alice = Employee.objects.create(organization=self.samson, name="alice", email="alice@x.test")
        bob = Employee.objects.create(organization=self.samson, name="bob", email="bob@x.test")
        grant = {"clientId": "c1", "displayText": "AI Mail", "scopes": [G + "gmail.readonly", "openid"]}
        gscan.save_tokens(self.samson, alice, [grant])
        gscan.save_tokens(self.samson, bob, [grant])
        gscan.save_tokens(self.samson, alice, [grant])
        apps = ConnectedApp.objects.filter(provider="google", external_id="c1")
        self.assertEqual(apps.count(), 2)
        self.assertEqual({a.owner for a in apps}, {alice, bob})
        self.assertEqual(AccessGrant.objects.filter(app__owner=alice).count(), 2)

    def test_owner_from_another_company_is_rejected(self):
        outsider = Employee.objects.create(organization=self.sensei, name="eve", email="eve@x.test")
        with self.assertRaises(ValidationError):
            gscan.save_tokens(self.samson, outsider, [{"clientId": "c1", "displayText": "X", "scopes": []}])
        self.assertFalse(ConnectedApp.objects.filter(owner=outsider).exists())

    def test_missing_grant_is_marked_removed_but_github_untouched(self):
        alice = Employee.objects.create(organization=self.samson, name="alice", email="alice@x.test")
        github_app = ConnectedApp.objects.create(organization=self.samson, name="renovate", provider="github")
        users = [{"primaryEmail": "alice@x.test", "name": {"fullName": "alice"}}]
        gscan.scan(self.samson, users, lambda email: [{"clientId": "c1", "displayText": "AI Mail", "scopes": []}])
        people, apps, removed = gscan.scan(self.samson, users, lambda email: [])
        self.assertEqual(removed, ["AI Mail (alice@x.test)"])
        github_app.refresh_from_db()
        self.assertIsNone(github_app.removed_at)


class ScanGoogleCommandTests(TestCase):
    def setUp(self):
        self.samson = Organization.objects.create(name="samson")
        User.objects.create_user(username="sanon", password="whdj12345")

    def test_fake_data_scan_saves_and_logs(self):
        call_command("scan_google", "samson", "sanon", "--fake-data", FAKE_FILE)
        self.assertEqual(Employee.objects.filter(organization=self.samson).count(), 3)
        self.assertEqual(ConnectedApp.objects.filter(provider="google").count(), 5)
        carol = Employee.objects.get(email="carol@acme-demo.test")
        self.assertFalse(carol.is_active)
        self.assertTrue(ConnectedApp.objects.filter(owner=carol).exists())
        entry = AuditLog.objects.order_by("id").last()
        self.assertIn("scanned Google (fake data)", entry.action)
        self.assertTrue(verify_chain())

    def test_without_fake_data_it_refuses_clearly(self):
        with self.assertRaises(CommandError):
            call_command("scan_google", "samson", "sanon")

    def test_unknown_organization_gives_clear_error(self):
        with self.assertRaises(CommandError):
            call_command("scan_google", "nope", "sanon", "--fake-data", FAKE_FILE)

    def test_page_flags_suspended_owner_with_access(self):
        member = User.objects.create_user(username="brad", password="whdj12345")
        Membership.objects.create(user=member, organization=self.samson)
        call_command("scan_google", "samson", "sanon", "--fake-data", FAKE_FILE)
        self.client.force_login(member)
        response = self.client.get(reverse("apps_list"))
        self.assertContains(response, "File Sync Pro")
        self.assertContains(response, "account suspended, app still has access", count=1)
        self.assertContains(response, "Risk: high")


STRONG = "vK9#rT2!mQ7pLx"


class SetupCommandTests(TestCase):
    def run_setup(self, *passwords, organization="Acme", username="hari"):
        with patch("core.management.commands.setup_accessdesk.getpass", side_effect=list(passwords)):
            call_command("setup_accessdesk", organization, username, f"{username}@acme.test")

    def test_fresh_install_creates_company_admin_and_membership(self):
        self.run_setup(STRONG, STRONG)
        user = User.objects.get(username="hari")
        self.assertTrue(user.is_superuser)
        membership = Membership.objects.get(user=user)
        self.assertEqual(membership.organization.name, "Acme")
        self.assertEqual(membership.role, Membership.Role.ADMIN)
        entry = AuditLog.objects.get()
        self.assertEqual(entry.action, "set up AccessDesk for Acme")
        self.assertTrue(verify_chain())

    def test_admin_can_log_in_and_sees_their_company(self):
        self.run_setup(STRONG, STRONG)
        self.assertTrue(self.client.login(username="hari", password=STRONG))
        response = self.client.get(reverse("hello"))
        self.assertContains(response, "Acme")

    def test_second_run_is_refused(self):
        self.run_setup(STRONG, STRONG)
        with self.assertRaises(CommandError):
            self.run_setup(STRONG, STRONG, organization="Evil", username="attacker")
        self.assertFalse(User.objects.filter(username="attacker").exists())
        self.assertFalse(Organization.objects.filter(name="Evil").exists())

    def test_passwords_that_dont_match_create_nothing(self):
        with self.assertRaises(CommandError):
            self.run_setup(STRONG, STRONG + "x")
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Organization.objects.count(), 0)

    def test_weak_password_is_rejected(self):
        with self.assertRaises(CommandError):
            self.run_setup("password", "password")
        self.assertEqual(User.objects.count(), 0)


class SetupAllOrNothingTests(TransactionTestCase):
    def test_failure_halfway_saves_nothing(self):
        User.objects.create_user(username="hari", password=STRONG)
        with patch("core.management.commands.setup_accessdesk.getpass", side_effect=[STRONG, STRONG]):
            with self.assertRaises(IntegrityError):
                call_command("setup_accessdesk", "Acme", "hari", "hari@acme.test")
        self.assertFalse(Organization.objects.filter(name="Acme").exists())
        self.assertEqual(Membership.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), 0)


class AdminSiteAuditTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(username="boss", password=STRONG)
        self.samson = Organization.objects.create(name="samson")
        self.worker = User.objects.create_user(username="worker", password=STRONG)
        self.membership = Membership.objects.create(user=self.worker, organization=self.samson)
        self.client.force_login(self.superuser)

    def test_role_change_in_admin_site_is_logged(self):
        url = reverse("admin:core_membership_change", args=[self.membership.id])
        self.client.post(url, {"user": self.worker.id, "organization": self.samson.id, "role": "admin"})
        self.membership.refresh_from_db()
        self.assertEqual(self.membership.role, "admin")
        entry = AuditLog.objects.order_by("id").last()
        self.assertEqual(entry.actor_name, "boss")
        self.assertIn("admin site changed membership 'worker - samson'", entry.action)
        self.assertTrue(verify_chain())

    def test_adding_and_deleting_in_admin_site_are_logged(self):
        self.client.post(reverse("admin:core_organization_add"), {"name": "newco"})
        newco = Organization.objects.get(name="newco")
        self.client.post(reverse("admin:core_organization_delete", args=[newco.id]), {"post": "yes"})
        actions = list(AuditLog.objects.order_by("id").values_list("action", flat=True))
        self.assertIn("admin site added organization 'newco' Added.", actions)
        self.assertIn("admin site deleted organization 'newco'", actions)
        self.assertTrue(verify_chain())


class VerifyAuditCommandTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="sanon", password=STRONG)
        record(self.user, "first")
        record(self.user, "second")

    def test_intact_log_passes(self):
        out = StringIO()
        call_command("verify_audit", stdout=out)
        self.assertIn("Audit log OK: 2 entries", out.getvalue())

    def test_tampered_log_fails(self):
        AuditLog.objects.filter(action="first").update(action="edited")
        with self.assertRaises(CommandError):
            call_command("verify_audit")


class ScanGitHubErrorTests(TestCase):
    def setUp(self):
        Organization.objects.create(name="samson")
        User.objects.create_user(username="sanon", password=STRONG)

    def test_unknown_organization_gives_clear_error(self):
        with self.assertRaises(CommandError):
            call_command("scan_github", "nope", "sanon")

    @patch.dict("os.environ", {"GITHUB_TOKEN": "", "GITHUB_ORG": ""})
    def test_missing_settings_give_clear_error(self):
        with self.assertRaisesMessage(CommandError, "Set GITHUB_TOKEN and GITHUB_ORG"):
            call_command("scan_github", "samson", "sanon")

    @patch.dict("os.environ", {"GITHUB_TOKEN": "secret-token-value", "GITHUB_ORG": "fake-org"})
    @patch("core.github.requests.get")
    def test_rejected_token_gives_clear_error_without_the_token(self, fake_get):
        response = fake_get.return_value
        response.status_code = 401
        response.raise_for_status.side_effect = requests.HTTPError(response=response)
        with self.assertRaises(CommandError) as caught:
            call_command("scan_github", "samson", "sanon")
        self.assertIn("401", str(caught.exception))
        self.assertNotIn("secret-token-value", str(caught.exception))

    @patch.dict("os.environ", {"GITHUB_TOKEN": "t", "GITHUB_ORG": "fake-org"})
    @patch("core.github.requests.get", side_effect=requests.ConnectionError())
    def test_github_unreachable_gives_clear_error(self, fake_get):
        with self.assertRaisesMessage(CommandError, "Could not reach GitHub"):
            call_command("scan_github", "samson", "sanon")


class ConnectedAppUniqueRuleTests(TestCase):
    def setUp(self):
        self.samson = Organization.objects.create(name="samson")
        self.sensei = Organization.objects.create(name="sensei")

    def test_same_github_app_twice_in_one_company_is_blocked(self):
        ConnectedApp.objects.create(organization=self.samson, name="renovate", provider="github")
        with self.assertRaises(IntegrityError):
            ConnectedApp.objects.create(organization=self.samson, name="renovate", provider="github")

    def test_same_github_app_in_two_companies_is_fine(self):
        ConnectedApp.objects.create(organization=self.samson, name="renovate", provider="github")
        ConnectedApp.objects.create(organization=self.sensei, name="renovate", provider="github")
        self.assertEqual(ConnectedApp.objects.count(), 2)

    def test_same_google_app_for_two_people_is_fine_but_not_twice_for_one(self):
        alice = Employee.objects.create(organization=self.samson, name="alice", email="alice@x.test")
        bob = Employee.objects.create(organization=self.samson, name="bob", email="bob@x.test")
        ConnectedApp.objects.create(organization=self.samson, owner=alice, name="AI Mail", provider="google", external_id="c1")
        ConnectedApp.objects.create(organization=self.samson, owner=bob, name="AI Mail", provider="google", external_id="c1")
        with self.assertRaises(IntegrityError):
            ConnectedApp.objects.create(organization=self.samson, owner=alice, name="AI Mail", provider="google", external_id="c1")

    def test_full_clean_reports_duplicate_before_saving(self):
        ConnectedApp.objects.create(organization=self.samson, name="renovate", provider="github")
        with self.assertRaises(ValidationError):
            ConnectedApp(organization=self.samson, name="renovate", provider="github").full_clean()
