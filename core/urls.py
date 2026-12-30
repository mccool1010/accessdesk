from django.urls import path 
from . import views

urlpatterns = [
    path("hello/", views.hello, name="hello"),
    path("organizations/add/", views.add_organization,name= "add_organization"),
    path("api/organizations/", views.OrganizationListAPI.as_view(), name="organization_list_api"),
    path("apps/", views.apps_list, name="apps_list"),
    
]