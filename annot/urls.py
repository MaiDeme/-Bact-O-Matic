from django.contrib import admin
from django.urls import path
from django.urls import include
from . import views


app_name = "annot"
urlpatterns = [   
    path("", views.example_view, name="example"),
    path("accounts/signup/", views.signup_view, name="signup"),
    path("annotation/list", views.annotations_list_view, name="annotation_list"),
    path("blast/", views.blast_search,name="blast"),
]
