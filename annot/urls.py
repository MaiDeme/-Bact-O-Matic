from django.contrib import admin
from django.urls import path
from django.urls import include
from . import views

app_name = "annot"
urlpatterns = [   
    path("", views.home_view, name="home"),
    path("accounts/signup/", views.signup_view, name="signup"),
    path("user/profile/", views.user_profile_view, name="user_profile"),
    path("user/profile/update/", views.UserProfileUpdateView.as_view(), name="user_profile_update"),
    path("user/profile/change-password/", views.change_password_view, name="change_password"),
    path("gene_protein/<str:pk>/", views.GeneProteinDetailView.as_view(), name="gene_protein_detail"),
    path("annotation/list/", views.annotations_list_view, name="annotation_list"),
    path("blast/", views.blast_search,name="blast"),
    path("genome/list/",views.genome_list_view,name="genome_list"),
    path("genome/<str:pk>/", views.GenomeDetailView.as_view(),name="genome_detail"),
    path("search/", views.genome_search_view, name="genome_search"),
    
]
