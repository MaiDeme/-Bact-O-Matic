from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import CreateView, DetailView
from django.views.generic.edit import UpdateView
from django.urls import reverse_lazy
from django.contrib.auth import login, update_session_auth_hash 
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm 
from django.http import JsonResponse

import requests
import time
import json
from django.core.serializers.json import DjangoJSONEncoder
from django.core.paginator import Paginator

from .forms import SignupForm, CustomUserUpdateForm, BlastForm
from .models import Annotation, GeneProtein, CustomUser, Genome, Chromosome

#view for the home page
def home_view(request):
    return render(request, 'annot/home.html')

# view for the sign up page
def signup_view(request):
     # Handle the case where the user submits the form (POST request)
    if request.method == 'POST':
        form = SignupForm(request.POST)
        if form.is_valid():
            # Save the new user to the database
            user = form.save() 
            # Log the user in after successful registration
            login(request, user)
            return redirect('annot/home.html')
    else:
        # Handle the case where the user simply accesses the signup page (GET request)
        form = SignupForm()
    return render(request, 'registration/signup.html', {'form': form})


# View to display user profile and related annotations
@login_required
def user_profile_view(request):
    user = request.user

    # Fetch annotations written by the user and validated annotations for validators
    written_annotations = Annotation.objects.filter(annotator=user)
    validated_annotations = Annotation.objects.filter(validator=user)

    context = {
        "user": user,
        "written_annotations": written_annotations,
        "validated_annotations": validated_annotations,
    }
    return render(request, "user/profile.html", context)

# View to update user profile
class UserProfileUpdateView(UpdateView):
    model = CustomUser
    form_class = CustomUserUpdateForm
    template_name = "user/profile_update.html"

    def get_object(self):
        # Ensure the logged-in user can only edit their own profile
        return self.request.user

    def get_success_url(self):
        # Redirect to the profile page after a successful update
        return "/user/profile/"

# View to change password
@login_required
def change_password_view(request):
    if request.method == 'POST':
        form = PasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            form.save()
            update_session_auth_hash(request, form.user)  # Keep the user logged in after password change
            return redirect("/user/profile/")
    else:
        form = PasswordChangeForm(user=request.user)

    return render(request, "user/change_password.html", {"form": form})


class GeneProteinDetailView(LoginRequiredMixin,DetailView):
    model = GeneProtein
    template_name = "annot/gene_protein_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        gene_protein = self.object

        # Fetch associated annotation, if any
        annotation = Annotation.objects.filter(gene_protein=gene_protein).first()
        context["is_annotated"] = bool(annotation)
        context["annotation"] = None

        if annotation:
            # Check if the annotation is visible to the user
            if annotation in Annotation.get_visible_annotations(self.request.user):
                context["annotation"] = annotation

        return context

@login_required
def annotations_list_view(request):
    # Get all visible annotations for the user
    annotations = Annotation.get_visible_annotations(request.user)

    # Paginate the annotations - 50 per page
    paginator = Paginator(annotations, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, "annot/annotation_list.html", {"page_obj": page_obj})


@login_required
def genome_list_view(request):
    genomes = Genome.objects.all()
  
    return render(request, "annot/genome_list.html", {"page_obj": genomes})


class GenomeDetailView(LoginRequiredMixin,DetailView):
    model = Genome
    template_name = "annot/genome_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        genome = self.object


        # Fetch Chromosomes
        chromosomes = Chromosome.objects.filter(genome=genome).values_list('id','end')
        # Group genes by chromosome
        genes_by_chromosome = {}
        for chrom in chromosomes:
            chrom_id,_ = chrom  # Unpack the tuple (id, end)
            genes_by_chromosome[chrom_id] = list(
                GeneProtein.objects.filter(chrom=chrom_id).values_list('id', 'start', 'end')
            )

        # Pass genes as JSON to the template
        context["chrom"] = list(map(list, chromosomes))
        context["genes"] = json.dumps(genes_by_chromosome, cls=DjangoJSONEncoder)

        return context

BLAST_URL = "https://blast.ncbi.nlm.nih.gov/Blast.cgi"

def blast_search(request):
    if request.method == 'POST' : 
        form = BlastForm(request.POST)
        if form.is_valid():
            sequence = form.cleaned_data['sequence']
            database = form.cleaned_data['database']
            
            # Soumission de la séquence 
            params = {
                "CMD": "Put",
                "PROGRAM": "blastn",
                "DATABASE": database,
                "QUERY": sequence
            }
            response = requests.post(BLAST_URL, data=params)
            if response.status_code == 200:
                rid = response.text.split("RID = ")[1].split("\n")[0].strip()

                # Attente des résultats 
                while True:
                    status = check_blast_status(rid)
                    if status:
                        results = get_blast_results(rid)
                        return render(request, "annot/results.html", {"results": results})
                    time.sleep(5)

    else:
        form = BlastForm()

    return render(request, "annot/submit_sequence.html", {"form": form})


def check_blast_status(rid):
    params = {"CMD": "Get", "RID": rid, "FORMAT_OBJECT": "SearchInfo"}
    response = requests.get(BLAST_URL, params=params)
    return "Status=READY" in response.text and "ThereAreHits=yes" in response.text

def get_blast_results(rid):
    params = {"CMD": "Get", "RID": rid, "FORMAT_TYPE": "Text"}
    response = requests.get(BLAST_URL, params=params)

    print("Réponse brute de l'API:",response.text)

    return response.text