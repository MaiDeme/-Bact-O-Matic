import re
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
from django.db.models import Q

import requests
import time
from django.core.paginator import Paginator
import re
from django.db.models import Q

from .forms import SignupForm, CustomUserUpdateForm, BlastForm, AnnotationForm, GenomeSearchForm
from .models import Annotation, GeneProtein, CustomUser, Genome, Chromosome, Gene, Protein
from .constants import AnnotationState

# view for the home page
def home_view(request):
    return render(request, 'annot/home.html')

#####################################
# Views for registration and profile
#####################################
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
            return redirect('annot:home')
    else:
        # Handle the case where the user simply accesses the signup page (GET request)
        form = SignupForm()
    return render(request, 'registration/signup.html', {'form': form})


# View to display user profile
@login_required
def user_profile_view(request):
    user = request.user
    is_annotator_or_validator = user.groups.filter(name__in=["Annotator", "Validator"]).exists()

    context = {
        "user": user,
        "is_annotator_or_validator": is_annotator_or_validator,
    }
    return render(request, "user/profile.html", context)

# View to update user profile
class UserProfileUpdateView(LoginRequiredMixin, UpdateView):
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

#####################################
# Views for genomes and gene/proteins 
#####################################

#view to display the list of genomes
@login_required
def genome_list_view(request):
    genomes = Genome.objects.all()
    return render(request, "annot/genome_list.html", {"page_obj": genomes})

#view to display information about a genome + summary of genes status
@login_required
def genome_detail_view(request, genome_id):
    genome = get_object_or_404(Genome, pk=genome_id)

    # Get stats for the genes
    gene_counts = GeneProtein.get_gene_counts_by_status(genome)

    return render(request, "annot/genome_detail.html", {
        "genome": genome,
        "gene_counts": gene_counts,
    })

#view to display list of genes in a genome, filtered by annotation
@login_required
def gene_list_view(request, genome_id, filter_type):
    genome = get_object_or_404(Genome, pk=genome_id)

    if filter_type == "validated":
        genes = GeneProtein.objects.filter_by_genome_and_annotation(genome, status=3)
    elif filter_type == "in_progress":
        genes = GeneProtein.objects.filter_by_genome_and_annotation(genome, status=[1, 2])
    elif filter_type == "no_annotation":
        genes_with_no_annotation = GeneProtein.objects.filter_by_genome_without_annotation(genome)
        genes_rejected_or_not_annotated = GeneProtein.objects.filter_by_genome_and_annotation(genome, status=[0, 4, 5])
        genes = genes_with_no_annotation | genes_rejected_or_not_annotated
    else:
        genes = GeneProtein.objects.filter(chrom__genome=genome)

    paginator = Paginator(genes, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, "annot/gene_list.html", {
        "genome_id" : genome_id,
        "page_obj": page_obj, 
        "genes": genes,
        "filter_type": filter_type,
    })

# View to display informations about a gene/a protein, annotations if available
class GeneProteinDetailView(LoginRequiredMixin, DetailView):
    model = GeneProtein
    template_name = "annot/gene_protein_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        geneprotein = self.object
        user = self.request.user
        context["gene"] = Gene.objects.get(id=geneprotein.id)
        context["protein"] = Protein.objects.get(id=geneprotein.id)

        context["annotation"] = geneprotein.current_annotation

        # if there isn't any annotation, or it is REJECTED or ABANDONED, and no one is working on it
        context["no_annotation"] = (geneprotein.current_status == None) | (geneprotein.current_status == AnnotationState.ABANDONED) | (geneprotein.current_status == AnnotationState.REJECTED)
        #if a geneprotein has the status NOT_ANNOTATED, but has been assigned to someone
        context["assigned_annot"] = geneprotein.current_status == AnnotationState.NOT_ANNOTATED
        #if the annotation in in_work/pending : the user who wrote it can see it
        context["inprogess_annot"]= (geneprotein.current_status == AnnotationState.IN_WORK) | (geneprotein.current_status == AnnotationState.PENDING)
        #if an annotation is pending, validator can access it
        context["pending_annot"] = geneprotein.current_status == AnnotationState.PENDING
         #if an validated annotation exists, every users can see it
        context["validated_annot"] = geneprotein.current_status == AnnotationState.VALIDATED

        #if user is a reader, he can only see validated annotation
        context["is_reader"] = user.groups.filter(name="Reader").exists()
        #if user is an annotator or validator, he can have information on the annotation history
        context["is_annotator_validator"] = user.groups.filter(name="Annotator").exists() | user.groups.filter(name="Validator").exists()
        #if user is an validator, he can have information on pending annotations
        context["is_validator"] = user.groups.filter(name="Validator").exists()
        #if user is a reader, he can only see validated annotation
        context["is_annot"] = user.groups.filter(name="Annotator").exists()

        #if the annotation in in_work/pending and the user wrote it, he can see it
        
        context["users_annot"] = geneprotein.current_annotation.annotator == user if geneprotein.current_status is not None else None
        

        return context
 
#####################################
# Views for annotations
#####################################  
 
# View to display informations about an annotation
class AnnotationDetailView(LoginRequiredMixin, DetailView):
    model = Annotation
    template_name = "annot/annotation_detail.html"
    context_object_name = "annotation"

    def get_object(self):
        # Vérifier que l'annotation appartient bien au gène donné dans l'URL
        gene_protein = get_object_or_404(GeneProtein, id=self.kwargs["gene_protein_id"])
        return get_object_or_404(Annotation, id=self.kwargs["pk"], gene_protein=gene_protein)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        annotation = self.object
        user = self.request.user
        gene_protein = annotation.gene_protein #make sure that the gene_id in the url is the same ?
        context["gene_protein"] = gene_protein

        
        # if the annotation comes from the initial loading
        context["initial"] = annotation.annotator == None

        # if the annotation is VALIDATED
        validated = annotation.status == AnnotationState.VALIDATED
        context["validated"] = validated
        # if the annotation is REJECTED 
        rejected = annotation.status == AnnotationState.REJECTED
        context["rejected"] = rejected
        # if the annotation is NOT_ANNOTATED (assigned but not started)
        context["assigned"] = annotation.status == AnnotationState.NOT_ANNOTATED
        # if the annotation is IN_WORK
        context["in_work"] = annotation.status == AnnotationState.IN_WORK
        # if the annotation is PENDING (submited, waiting for validation)
        pending = annotation.status == AnnotationState.PENDING
        # if the annotation is ABANDONED 
        abandoned = annotation.status == AnnotationState.ABANDONED
        context["abondoned"]  = abandoned
        # if the annotation has been submited (and is PENDING, VALIDATED or REJECTED)
        context["submited"] = annotation.status == AnnotationState.PENDING | annotation.status == AnnotationState.VALIDATED | annotation.status == AnnotationState.REJECTED
        #if the annotation is done (VALIDATED, REJECTED or ABANDONED)
        done = rejected | validated | abandoned


        #if user is a reader, he can only see validated annotation
        #if user is an annotator or validator, he can have information on the rejected/abondoned annotation
        is_annotator_validator = user.groups.filter(name="Annotator").exists() | user.groups.filter(name="Validator").exists()
        context["is_annotator_validator"] = is_annotator_validator
        #if user is an validator, he can have information on pending annotations
        is_validator = user.groups.filter(name="Validator").exists()

        #if the user wrote the annotation, he can see it
        users_annot = annotation.annotator == user 
        #if the user is a validator and the annotation in pending, he can see it
        can_validate = pending & is_validator
        context["can_validate"] = can_validate 
        # if is an annotator or validator, he can have information on the rejected/abondoned annotation
        context["can_see_annot"] = users_annot | can_validate | (is_annotator_validator & done)

        return context
        

# View to create or edit an annotation
@login_required
@permission_required('app.add_annotation', raise_exception=True)
def create_or_edit_annotation(request, gene_protein_id):
    gene_protein = get_object_or_404(GeneProtein, id=gene_protein_id)

    # Fetch the user's annotation if it exists + ensure that annotation status is in_work
    annotation = Annotation.objects.filter(gene_protein=gene_protein, annotator=request.user, status__in=[AnnotationState.IN_WORK, AnnotationState.NOT_ANNOTATED]).first()

    # Redirect if no annotation is found
    if annotation and annotation.status == AnnotationState.PENDING:
        return redirect('annot:gene_protein_detail', pk=gene_protein_id)

    if request.method == 'POST':
        form = AnnotationForm(request.POST, instance=annotation)
        if form.is_valid():
            annotation = form.save(commit=False)
            annotation.gene_protein = gene_protein
            annotation.annotator = request.user
            if 'submit' in request.POST:  # Check if the submit button was clicked
                annotation.status = AnnotationState.PENDING
            else:
                annotation.status = AnnotationState.IN_WORK
            annotation.save()
            return redirect('annot:gene_protein_detail', pk=gene_protein_id)
    else:
        form = AnnotationForm(instance=annotation)

    return render(request, 'annot/create_annotation.html', {'form': form, 'gene_protein': gene_protein, 'annotation': annotation})

# View to display annotations linked to a gene
# only visible to user with add_annotation permission = Annotator or Validator
@login_required
@permission_required('app.add_annotation', raise_exception=True)
def gene_annotation_list_view(request, gene_protein_id):
    annotations = Annotation.objects.filter_by_gene(gene_protein_id)

    # Paginate the filtered annotations
    paginator = Paginator(annotations, 30)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "annot/annotation_list.html", {
            "annotations": annotations,
            "page_obj": page_obj})

# View to display a summary of annotations written/validated by a user
@login_required
def user_annotations_view(request):
    user = request.user

    # Obtenir les annotations de l'utilisateur
    annotations = Annotation.get_user_annotations(user)

    # Calculer les aperçus pour chaque catégorie
    previews = {key: value[:10] for key, value in annotations.items()}

    # Calculer les totaux pour chaque catégorie
    totals = {key: value.count() for key, value in annotations.items()}

    return render(request, "annot/user_annotation.html", {
        "previews": previews,
        "totals": totals,
    })


# View to display annotations written/validated by a user filtered by annotation status
def user_annotation_list_view(request, filter_type):
    user = request.user

    # Filtrer les annotations selon le type demandé
    if filter_type == "in_progress":
        annotations = Annotation.objects.by_annotator_and_status(user, [1])
    elif filter_type == "pending":
        annotations = Annotation.objects.by_annotator_and_status(user, [2])
    elif filter_type == "validated":
        annotations = Annotation.objects.by_annotator_and_status(user, [3])
    elif filter_type == "rejected":
        annotations = Annotation.objects.by_annotator_and_status(user, [4])
    elif filter_type == "validated_by_me":
        annotations = Annotation.objects.validated_or_rejected_by_validator(user, [3])
    elif filter_type == "rejected_by_me":
        annotations = Annotation.objects.validated_or_rejected_by_validator(user, [4])
    else:
        annotations = Annotation.objects.none()


    # Paginate the filtered annotations
    paginator = Paginator(annotations, 50)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "annot/annotation_list.html", {
        "annotations": annotations,
        "page_obj": page_obj})


#####################################
# Views for search
#####################################  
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


#####################################
# Views for BLAST
#####################################  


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
