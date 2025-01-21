from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import CreateView, DetailView
from django.views.generic.edit import UpdateView
from django.urls import reverse_lazy
from django.contrib.auth import login, update_session_auth_hash 
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.forms import PasswordChangeForm 
from django.http import HttpResponseForbidden
from django.utils.timezone import now

import requests
import time
from django.core.paginator import Paginator
import re
from django.db.models import Q

from .forms import SignupForm, CustomUserUpdateForm, BlastForm, AnnotationForm, GenomeSearchForm
from .models import Annotation, GeneProtein, CustomUser, Genome, Chromosome,Gene,Protein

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



class GeneProteinDetailView(LoginRequiredMixin, DetailView):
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

        # Pass permission to annotate if the user has the required permission
        context["can_annotate"] = not annotation and self.request.user.has_perm('app.add_annotation')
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


class GenomeDetailView(LoginRequiredMixin, DetailView):
    model = Genome
    template_name = "annot/genome_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        genome = self.object
        chromosomes = Chromosome.objects.filter(genome=genome)
        context["chromosomes"] = chromosomes

        # Annotated gene/proteins filtered by categories
        validated_annotations = GeneProtein.objects.filter(
            id__in=Annotation.objects.filter(status=Annotation.State.VALIDATED).values_list("gene_protein", flat=True),
            chrom__in=chromosomes
        )

        in_work_annotations = GeneProtein.objects.filter(
            id__in=Annotation.objects.filter(
                status__in=[Annotation.State.IN_WORK, Annotation.State.PENDING]
            ).values_list("gene_protein", flat=True),
            chrom__in=chromosomes
        )

        no_annotations = GeneProtein.objects.filter(
            chrom__in=chromosomes
        ).exclude(
            id__in=Annotation.objects.exclude(
                status=Annotation.State.REJECTED
            ).values_list("gene_protein", flat=True)
        )

        context["validated_count"] = validated_annotations.count()
        context["in_work_count"] = in_work_annotations.count()
        context["no_annotation_count"] = no_annotations.count()

        return context

@login_required
def validated_genes_view(request, genome_id):
    genome = get_object_or_404(Genome, id=genome_id)
    chromosomes = Chromosome.objects.filter(genome=genome)
    validated_genes = Annotation.objects.filter(
        status=Annotation.State.VALIDATED,
        gene_protein__chrom__in=chromosomes
    )

    paginator = Paginator(validated_genes, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, "annot/gene_list.html", {"page_obj": page_obj, "genome": genome})

@login_required
def in_work_genes_view(request, genome_id):
    genome = get_object_or_404(Genome, id=genome_id)
    chromosomes = Chromosome.objects.filter(genome=genome)
    in_work_genes = Annotation.objects.filter(
        status__in=[Annotation.State.IN_WORK, Annotation.State.PENDING],
        gene_protein__chrom__in=chromosomes
    )

    paginator = Paginator(in_work_genes, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, "annot/gene_list.html", {"page_obj": page_obj, "genome": genome})

@login_required
def no_annotation_genes_view(request, genome_id):
    genome = get_object_or_404(Genome, id=genome_id)
    chromosomes = Chromosome.objects.filter(genome=genome)
    no_annotation_genes = GeneProtein.objects.filter(
        chrom__in=chromosomes
    ).exclude(
        id__in=Annotation.objects.exclude(
            status=Annotation.State.REJECTED
        ).values_list("gene_protein", flat=True)
    )

    paginator = Paginator(no_annotation_genes, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, "annot/gene_list.html", {"page_obj": page_obj, "genome": genome})



# View to cannotate a gene
@login_required
@permission_required('app.add_annotation', raise_exception=True)
def create_annotation(request, gene_protein_id):
    gene_protein = get_object_or_404(GeneProtein, id=gene_protein_id)

    # Check if an annotation already exists for this gene and is not rejected
    existing_annotations = Annotation.objects.filter(gene_protein=gene_protein).exclude(status=Annotation.State.REJECTED)

    if existing_annotations.exists():
        return redirect('annot:gene_protein_detail', pk=gene_protein_id)

    if request.method == 'POST':
        form = AnnotationForm(request.POST)
        if form.is_valid():
            annotation = form.save(commit=False)
            annotation.gene_protein = gene_protein
            annotation.annotator = request.user
            annotation.status = Annotation.State.IN_WORK
            annotation.save()
            return redirect('annot:gene_protein_detail', pk=gene_protein_id)
    else:
        form = AnnotationForm()

    return render(request, 'annot/create_annotation.html', {'form': form, 'gene_protein': gene_protein})



# View to edit an existing annotation
@login_required
def edit_annotation(request, annotation_id):
    annotation = get_object_or_404(Annotation, id=annotation_id)

    # Ensure the logged-in user is the annotator and the annotation is editable
    if annotation.annotator != request.user:
        return HttpResponseForbidden("You are not allowed to edit this annotation.")
    if annotation.status != Annotation.State.IN_WORK:
        return HttpResponseForbidden("This annotation cannot be edited.")

    if request.method == 'POST':
        form = AnnotationForm(request.POST, instance=annotation)
        if form.is_valid():
            annotation = form.save()
            # If the user clicks "Submit", change status to PENDING and set annotation_time
            if 'submit' in request.POST:
                annotation.status = Annotation.State.PENDING
                annotation.annotation_time = now()
            annotation.save()
            return redirect('user_profile')
    else:
        form = AnnotationForm(instance=annotation)

    return render(request, 'annot/edit_annotation.html', {'form': form, 'annotation': annotation})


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
                is_nucleotide = re.fullmatch(r'^[ATGCN%]*$', sequence) is not None
                is_protein = re.fullmatch(r'^[ACDEFGHIKLMNPQRSTVWY%]*$', sequence) is not None
                print("nucleooooo",is_nucleotide, is_protein)
                if is_nucleotide:

                    # Search in Gene only
                    query = Q(nucleotide_sequence__icontains=sequence)
                    print(query)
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
                    print(results)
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
            print('error')
            error_message = "No results found matching the provided criteria."
    print(error_message)
    # Paginate results
    results = results.order_by('id') if results else None
    paginator = Paginator(results, 15) if results else None
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number) if paginator else None

    return render(request, "annot/genome_search.html", {
        'form': form,
        'page_obj': page_obj,
        'error_message': error_message,
    })
