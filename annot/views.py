from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import CreateView, DetailView
from django.views.generic.edit import UpdateView
from django.urls import reverse_lazy
from django.contrib.auth import login, update_session_auth_hash 
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm 
from django.http import JsonResponse
from django.shortcuts import render
import re
from django.core.paginator import Paginator
from django.db.models import Q
from .forms import GenomeSearchForm
import requests
import time
from django.core.paginator import Paginator
from .forms import SignupForm, CustomUserUpdateForm, BlastForm
from .models import Annotation, GeneProtein, CustomUser, Genome, Chromosome,Gene, Protein

# view for the home page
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
        chromosomes = Chromosome.objects.filter(genome=genome)
        context["chromosomes"] = chromosomes

        # Fetch GeneProteins associated with these chromosomes
        gen_prot = GeneProtein.objects.filter(chrom__in=chromosomes)

        # Paginate the GeneProteins - 50 per page
        paginator = Paginator(gen_prot, 50)
        page_number = self.request.GET.get('page')
        page_obj = paginator.get_page(page_number)

        context["page_obj"] = page_obj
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

def genome_search_view(request):
    """
    Handle genome and gene/protein searches based on user input.
    """
    form = GenomeSearchForm(request.GET or None)  # Load the form
    results = None  # Store search results
    error_message = None  # Message if no results found

    if form.is_valid():
        # Extract cleaned data from the form
        output_type = form.cleaned_data['output_type']
        sequence = form.cleaned_data.get('sequence')
        species = form.cleaned_data.get('species')
        chromosome = form.cleaned_data.get('chromosome')
        gene = form.cleaned_data.get('gene')
        transcript = form.cleaned_data.get('transcript')
        function = form.cleaned_data.get('function')

        if output_type == 'genome':
            # Search in Genome model
            query = Q()
            if sequence:
                query &= Q(chromosome__sequence__icontains=sequence)
            if species:
                query &= Q(species__icontains=species)
            if chromosome:
                query &= Q(chromosome__id__icontains=chromosome)
            results = Genome.objects.filter(query)

        elif output_type == 'gene_protein':
            # Separate Gene and Protein searches
            if sequence:
                # Check if sequence is DNA or protein
                is_nucleotide = re.fullmatch(r'^[ATGCN]*$', sequence) is not None
                is_protein = re.fullmatch(r'^[ACDEFGHIKLMNPQRSTVWY]*$', sequence) is not None

                if is_nucleotide:
                    # Search in Gene only
                    query = Q(nucleotide_sequence__icontains=sequence)
                    if species:
                        query &= Q(chrom__genome__species__icontains=species)
                    if chromosome:
                        query &= Q(chrom__id__icontains=chromosome)
                    if gene:
                        query &= Q(id__icontains=gene)
                    if transcript:
                        query &= Q(annotation__gene__icontains=transcript)
                    if function:
                        query &= Q(annotation__description__icontains=function)
                    results = Gene.objects.filter(query).select_related('chrom', 'chrom__genome')

                elif is_protein:
                    # Search in Protein only
                    query = Q(protein_sequence__icontains=sequence)
                    if species:
                        query &= Q(chrom__genome__species__icontains=species)
                    if chromosome:
                        query &= Q(chrom__id__icontains=chromosome)
                    if gene:
                        query &= Q(id__icontains=gene)
                    if transcript:
                        query &= Q(annotation__gene__icontains=transcript)
                    if function:
                        query &= Q(annotation__description__icontains=function)
                    results = Protein.objects.filter(query).select_related('chrom', 'chrom__genome')

                else:
                    # Invalid sequence format
                    error_message = "The provided sequence is neither a valid DNA nor protein sequence."

            else:
                # Search both Gene and Protein when no sequence is provided
                gene_query = Q()
                protein_query = Q()
                if species:
                    gene_query &= Q(chrom__genome__species__icontains=species)
                    protein_query &= Q(chrom__genome__species__icontains=species)
                if chromosome:
                    gene_query &= Q(chrom__id__icontains=chromosome)
                    protein_query &= Q(chrom__id__icontains=chromosome)
                if gene:
                    gene_query &= Q(id__icontains=gene)
                    protein_query &= Q(id__icontains=gene)
                if transcript:
                    gene_query &= Q(annotation__gene__icontains=transcript)
                    protein_query &= Q(annotation__gene__icontains=transcript)
                if function:
                    gene_query &= Q(annotation__description__icontains=function)
                    protein_query &= Q(annotation__description__icontains=function)

                gene_results = Gene.objects.filter(gene_query).select_related('chrom', 'chrom__genome')
                protein_results = Protein.objects.filter(protein_query).select_related('chrom', 'chrom__genome')
                results = list(gene_results) + list(protein_results)

        # Handle case when no results are found
        if not results:
            error_message = "No results found matching the provided criteria."

    # Paginate results
    paginator = Paginator(results, 15) if results else None
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number) if paginator else None

    return render(request, "annot/genome_search.html", {
        'form': form,
        'page_obj': page_obj,
        'error_message': error_message,
    })
