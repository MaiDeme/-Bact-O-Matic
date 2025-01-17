from django.contrib import admin
from django.urls import path
from django.urls import include
from . import views

app_name = "annot"
urlpatterns = [   
    path("", views.home_view, name="home"),
    path("accounts/signup/", views.signup_view, name="signup"),
    path("gene_protein/<str:pk>/", views.GeneProteinDetailView.as_view(), name="gene_protein_detail"),
    path("annotation/list", views.annotations_list_view, name="annotation_list"),
    path("blast/", views.blast_search,name="blast"),
]
