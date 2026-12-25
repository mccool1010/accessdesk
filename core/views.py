from django.shortcuts import render , redirect
from .forms import OrganizationForm
from .models import Organization
from rest_framework import generics
from .serializers import OrganizationSerializer
from django.core.exceptions import PermissionDenied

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
            form.save()
            return redirect("hello")
    else: 
        form = OrganizationForm()
    return render(request , "core/add_organization.html",{"form":form})


class OrganizationListAPI(generics.ListAPIView):
        serializer_class = OrganizationSerializer
        def get_queryset(self):
          return Organization.objects.filter(membership__user=self.request.user)
    
        