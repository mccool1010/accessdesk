from django.test import TestCase , Client
from django.urls import reverse
from .models import Organization , Employee , ConnectedApp , AccessGrant , Membership , AuditLog
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.core.exceptions import ValidationError
from .audit import record, verify_chain
from unittest.mock import patch
from .github import fetch_installations, save_installations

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


class AddOrganizationTest(TestCase):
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


class AddOrganizationAPITests(TestCase):   
        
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


class GitHubFetchTests(TestCase):
    @patch("core.github.requests.get")
    def test_returns_installations_and_sends_token(self, fake_get):
        fake_get.return_value.json.return_value = {
            "installations": [{"app_slug": "renovate", "permissions": {"contents": "write"}}]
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
            {"app_slug": "renovate", "permissions": {"contents": "write", "members": "read"}},
        ]

    def test_saves_app_and_its_permissions(self):
        save_installations(self.samson, self.installations)
        app = ConnectedApp.objects.get(name="renovate")
        self.assertEqual(app.provider, "github")
        self.assertEqual(app.organization, self.samson)
        self.assertIsNone(app.owner)
        scopes = sorted(grant.scope for grant in AccessGrant.objects.filter(app=app))
        self.assertEqual(scopes, ["contents:write", "members:read"])

    def test_scanning_twice_makes_no_duplicates(self):
        save_installations(self.samson, self.installations)
        save_installations(self.samson, self.installations)
        self.assertEqual(ConnectedApp.objects.count(), 1)
        self.assertEqual(AccessGrant.objects.count(), 2)
