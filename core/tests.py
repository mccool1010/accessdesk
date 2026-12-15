from django.test import TestCase , Client
from django.urls import reverse
from .models import Organization



class HelloPageTests(TestCase):
    def test_hello_page_loads(self):
        response = self.client.get(reverse("hello"))
        self.assertEqual(response.status_code, 200)
class AddOrganizationTest(TestCase):
    
    
    def test_valid_organization(self):
        response = self.client.post(reverse( "add_organization"),{"name":"sanon"})
        self.assertEqual(Organization.objects.count(),1)
        self.assertRedirects(response, reverse("hello"))
    
    
    def test_duplicate_name_is_rejected(self):
        Organization.objects.create(name="sanon")                              # already exists
        response = self.client.post(reverse("add_organization"), {"name": "sanon"})
        self.assertEqual(Organization.objects.count(), 1)                 
        self.assertEqual(response.status_code, 200)  
    
    
    def test_post_without_csrf_token_is_blocked(self):
        strict_client = Client(enforce_csrf_checks=True)
        response = strict_client.post(reverse("add_organization"), {"name": "sanon"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Organization.objects.count(), 0)