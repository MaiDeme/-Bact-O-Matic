from django.contrib import admin
from django.urls import path
from django.views.generic.base import RedirectView
from . import views

app_name = "annot"
urlpatterns = [   
    path("", views.home_view, name="home"),
    path("accounts/signup/", views.signup_view, name="signup"),
    path("user/profile/", views.user_profile_view, name="user_profile"),
    path("user/profile/update/", views.UserProfileUpdateView.as_view(), name="user_profile_update"),
    path("user/profile/change-password/", views.change_password_view, name="change_password"),
    path("my-annotations/", views.user_annotations_view, name="user_annotations"),
    path("my-annotations/<str:filter_type>/", views.user_annotations_list_view, name="user_annotations_list"),
    path("gene_protein/<str:pk>/", views.GeneProteinDetailView.as_view(), name="gene_protein_detail"),
    path('annotate/<str:gene_protein_id>/', views.create_or_edit_annotation, name='create_edit_annotation'),
    path("blast/", views.blast_search,name="blast"),
    path("genome/list/",views.genome_list_view,name="genome_list"),
    path("genome/<str:genome_id>/", views.genome_detail_view, name="genome_detail"),
    path("genome/<str:genome_id>/genes/<str:filter_type>/", views.gene_list_view, name="gene_list"),
    path("search/", views.genome_search_view, name="genome_search"),
]
