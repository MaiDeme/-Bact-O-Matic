from django.contrib import admin
from django.urls import path
from django.urls import include
from . import views


app_name = "annot"
urlpatterns = [   
    path("blast/", views.blast_search,name="blast")
]