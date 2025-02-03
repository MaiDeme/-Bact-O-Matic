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
    path("my-annotations/<str:filter_type>/", views.user_annotation_list_view, name="user_annotation_list"),

    path("gene/<str:pk>/", views.GeneProteinDetailView.as_view(), name="gene_protein_detail"),
    path("gene/<str:gene_protein_id>/annotation/", views.gene_annotation_list_view ,name="gene_annotation_list"),
    path("gene/<str:gene_protein_id>/annotation/<int:pk>/", views.AnnotationDetailView.as_view(), name="annotation_detail"),
    path('gene/<str:gene_protein_id>/annotate', views.create_or_edit_annotation, name='create_edit_annotation'),

    
    path("blast/status/<int:task_id>/", views.blast_status, name="blast_status"),
    path("blast/status/api/<int:task_id>/", views.get_task_status, name="get_task_status"),
    path("genome/list/",views.genome_list_view,name="genome_list"),
    path("genome/<str:pk>/", views.GenomeDetailView.as_view(), name="genome_detail"),
    path("genome/<str:genome_id>/genes/<str:filter_type>/", views.gene_list_view, name="gene_list"),

    path("blast/", views.blast_search,name="blast"),
    path("uniprot_blast/",views.blast_uniprot_search,name="blast_uniprot"),

    path("search/", views.genome_search_view, name="genome_search"),
    path("search_results/",views.genome_search_view, name= "search_results"),
    path("api/chromosome/<str:chromosome_id>/segment/", views.get_chromosome_segment, name="get_chromosome_segment"),
    path("api/chromosome/<str:chromosome_id>/", views.get_genes, name="get_genes"),]
