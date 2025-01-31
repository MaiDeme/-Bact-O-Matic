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
    path("user/user_annotations/", views.user_annotations_list_view, name="user_annotations"),
    path("gene_protein/<str:pk>/", views.GeneProteinDetailView.as_view(), name="gene_protein_detail"),
    path("annotation/list/", views.annotations_list_view, name="annotation_list"),
    path('annotate/<str:gene_protein_id>/', views.create_or_edit_annotation, name='create_edit_annotation'),
    path("blast/", views.blast_search,name="blast"),
    path("genome/list/",views.genome_list_view,name="genome_list"),
    path("genome/<str:pk>/", views.GenomeDetailView.as_view(),name="genome_detail"),
    path("genome/<str:genome_id>/validated-genes/", views.validated_genes_view, name="validated_genes"),
    path("genome/<str:genome_id>/validated-genes/", views.validated_genes_view, name="validated_genes"),
    path("genome/<str:genome_id>/in-work-genes/", views.in_work_genes_view, name="in_work_genes"),
    path("genome/<str:genome_id>/no-annotation-genes/", views.no_annotation_genes_view, name="no_annotation_genes"),
    path("search/", views.genome_search_view, name="genome_search"),
    path("search_results/",views.genome_search_view, name= "search_results"),
    path("api/chromosome/<str:chromosome_id>/segment/", views.get_chromosome_segment, name="get_chromosome_segment"),
    path("api/chromosome/<str:chromosome_id>/", views.get_genes, name="get_genes"),]
