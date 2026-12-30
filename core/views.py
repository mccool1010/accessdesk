from django.shortcuts import render , redirect
from .forms import OrganizationForm
from .models import Organization
from rest_framework import generics
from .serializers import OrganizationSerializer
from django.core.exceptions import PermissionDenied
from .audit import record
from .models import ConnectedApp
from .risk import risk_level
from .github import installation_settings_url
import os
def hello(request):
    my_organization = Organization.objects.filter(membership__user=request.user).first()
    context = {"team_name": my_organization}
    return render(request,"core/hello.html", context)

def add_organization(request):
    
    if not request.user.is_superuser:
        raise PermissionDenied
    if request.method == "POST":
        form = OrganizationForm(request.POST)
        if form.is_valid():
            organization = form.save()
            record(request.user, f"created organization {organization.name}", organization)
            return redirect("hello")
    else: 
        form = OrganizationForm()
    return render(request , "core/add_organization.html",{"form":form})
def apps_list(request):
    github_org = os.environ.get("GITHUB_ORG")
    apps = ConnectedApp.objects.filter(organization__membership__user=request.user)
    rows = []
    for app in apps:
        scopes = [grant.scope for grant in app.accessgrant_set.all()]
        rows.append({"app": app, "scopes": scopes, "risk": risk_level(scopes), "manage_url": installation_settings_url(github_org, app.installation_id)})
    return render(request, "core/apps_list.html", {"rows": rows})

class OrganizationListAPI(generics.ListAPIView):
        serializer_class = OrganizationSerializer
        def get_queryset(self):
          return Organization.objects.filter(membership__user=self.request.user)
    
    
        