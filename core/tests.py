from django.test import TestCase , Client
from django.urls import reverse
from .models import Organization
from django.contrib.auth.models import User


class HelloPageTests(TestCase):
    def setUp(self):
        member = User.objects.create_user(username="sanon", password="whdj12345")
        self.client.force_login(member)


    def test_hello_page_loads(self):
        response = self.client.get(reverse("hello"))
        self.assertEqual(response.status_code, 200)


class AddOrganizationTest(TestCase):
    def setUp(self):
        member = User.objects.create_user(username="sanon", password="whdj12345")
        self.client.force_login(member)
        
    def test_valid_organization(self):
        response = self.client.post(reverse( "add_organization"),{"name":"sanon"})
        self.assertEqual(Organization.objects.count(),1)
        self.assertRedirects(response, reverse("hello"))
    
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


class AddOrganizationAPITests(TestCase):   
        
    def test_logged_out_user_is_blocked(self):
        response = self.client.get(reverse("organization_list_api"))
        self.assertEqual(response.status_code, 403)

    def test_logged_in_user_sees_organizations(self):
        Organization.objects.create(name="sanon")
        user = User.objects.create_user(username="sanon", password="pass12345")
        self.client.force_login(user)
        response = self.client.get(reverse("organization_list_api"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["name"], "sanon")

