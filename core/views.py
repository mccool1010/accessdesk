from django.shortcuts import render
from django.http import HttpResponse 


def hello(request):
    context = {"team_name": "samson"}
    return render(request,"core/hello.html", context)
