from django.shortcuts import render , redirect
from .forms import OrganizationForm
from .models import Organization
from rest_framework import generics
from .serializers import OrganizationSerializer

def hello(request):
    newest = Organization.objects.order_by("created_at").last()
    context = {"team_name": newest}
    return render(request,"core/hello.html", context)

def add_organization(request):
    if request.method == "POST":
        form = OrganizationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("hello")
    else: 
        form = OrganizationForm()
    return render(request , "core/add_organization.html",{"form":form})


class OrganizationListAPI(generics.ListAPIView):
    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer