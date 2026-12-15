from django.urls import path 
from . import views

urlpatterns = [
    path("hello/", views.hello, name="hello"),
    path("organizations/add/", views.add_organization,name= "add_organization")
    
]