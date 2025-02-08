from django.contrib import admin
from django.urls import path
from django.views.generic.base import RedirectView
from . import views

app_name = "annot"
urlpatterns = [   
    path("", views.home_view, name="home"),
    path("accounts/login/", views.login_view, name="login"),
    path("accounts/signup/", views.signup_view, name="signup"),
    path("user/profile/", views.user_profile_view, name="user_profile"),
    path("user/profile/update/", views.update_user_profile, name="user_profile_update"),
    path("user/profile/change-password/", views.change_password_view, name="change_password"),
    path('cuser/confirm_logout/', views.confirm_logout, name='confirm_logout'),
    
    path("my-annotations/", views.user_annotations_view, name="user_annotations"),
    path("my-annotations/pick/", views.user_annotation_pick_view, name="user_annotation_pick"),
    path("my-annotations/<str:filter_type>/", views.user_annotation_list_view, name="user_annotation_list"),
    path("my-available-sequences/<str:filter_type>/", views.user_gene_list_view, name="user_gene_list"),

    path("gene/<str:pk>/", views.GeneProteinDetailView.as_view(), name="gene_protein_detail"),
    path("gene/<str:gene_protein_id>/annotation/", views.gene_annotation_list_view ,name="gene_annotation_list"),
    path("gene/<str:gene_protein_id>/annotation/<int:annotation_id>/", views.AnnotationDetailView.as_view(), name="annotation_detail"),
    path("gene/<str:gene_protein_id>/annotation/create/", views.create_annotation, name="create_annotation"),
    path("gene/<str:gene_protein_id>/annotation/<int:annotation_id>/edit/", views.edit_annotation, name="edit_annotation"),

    path("gene/<str:gene_protein_id>/annotation/<int:annotation_id>/refuse/", views.refuse_annotation, name="refuse_annotation"),
    path("gene/<str:gene_protein_id>/annotation/<int:annotation_id>/abandon/", views.abandon_annotation, name="abandon_annotation"),
    path("gene/<str:gene_protein_id>/annotation/<int:annotation_id>/defer/", views.defer_annotation, name="defer_request"),
  
    path("gene/<str:gene_protein_id>/annotation/<int:annotation_id>/submit", views.submit_annotation, name="submit_annotation"),
    path("gene/<str:gene_protein_id>/annotation/<int:annotation_id>/assess", views.assess_annotation, name="assess_annotation"),
    
    path("blast/status/<int:task_id>/", views.blast_status, name="blast_status"),
    path("blast/status/api/<int:task_id>/", views.get_task_status, name="get_task_status"),
    path("genome/list/",views.genome_list_view,name="genome_list"),
    path("genome/<str:pk>/", views.GenomeDetailView.as_view(), name="genome_detail"),
    path("genome/<str:genome_id>/genes/<str:filter_type>/", views.gene_list_view, name="gene_list"),

    path("blast/", views.blast_search,name="blast"),
    path("blast/download/<int:task_id>/", views.dowload_blast_result, name='download_blast_results'),
    path("blast_result/<str:id_seq>/",views.blast_result_view,name='blast_result'),
    path("search/", views.genome_search_view, name="genome_search"),
    path("search_results/",views.genome_search_view, name= "search_results"),
    path("api/chromosome/<str:chromosome_id>/segment/", views.get_chromosome_segment, name="get_chromosome_segment"),
    path("api/chromosome/<str:chromosome_id>/", views.get_genes, name="get_genes"),
    path("api/request-sequence/", views.request_annotation, name="request_sequence"),

    path('download/', views.download_results, name='download_results'),

    
    ]
