import re
from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import CreateView, DetailView
from django.views.generic.edit import UpdateView
from django.urls import reverse_lazy
from django.contrib.auth import login, update_session_auth_hash 
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.forms import PasswordChangeForm 
from django.http import HttpResponseForbidden, JsonResponse
from django.utils.timezone import now
from django.db.models import Q 

import requests
import threading
import time
from django.core.paginator import Paginator
import re
from django.db.models import Q

from .forms import SignupForm, CustomUserUpdateForm, BlastForm, AnnotationForm, GenomeSearchForm
from .models import Annotation, GeneProtein, CustomUser, Genome, Chromosome, Gene, Protein, BlastTask
from annot. tasks import run_blast_task 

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


# View to display informations about a gene/a protein, annotations if available
class GeneProteinDetailView(LoginRequiredMixin, DetailView):
    model = GeneProtein
    template_name = "annot/gene_protein_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        gene_protein = self.object

        # Fetch associated annotation for the current user
        user_annotation = Annotation.objects.filter(gene_protein=gene_protein, annotator=self.request.user).first()
        context["is_annotated"] = bool(user_annotation)
        context["annotation"] = user_annotation

        # Check user permissions and the annotation's status
        context["can_annotate"] = (
            not user_annotation and self.request.user.groups.filter(name="Annotator").exists()
        )
        context["can_edit"] = (
            user_annotation and user_annotation.status == Annotation.State.IN_WORK
        )

        return context
    
# View to create or edit an annotation
@login_required
@permission_required('app.add_annotation', raise_exception=True)
def create_or_edit_annotation(request, gene_protein_id):
    gene_protein = get_object_or_404(GeneProtein, id=gene_protein_id)

    # Fetch the user's annotation if it exists + ensure that annotation status is in_work
    annotation = Annotation.objects.filter(gene_protein=gene_protein, annotator=request.user, status__in=[Annotation.State.IN_WORK, Annotation.State.NOT_ANNOTATED]).first()

    # Redirect if no annotation is found
    if annotation and annotation.status == Annotation.State.PENDING:
        return redirect('annot:gene_protein_detail', pk=gene_protein_id)

    if request.method == 'POST':
        form = AnnotationForm(request.POST, instance=annotation)
        if form.is_valid():
            annotation = form.save(commit=False)
            annotation.gene_protein = gene_protein
            annotation.annotator = request.user
            if 'submit' in request.POST:  # Check if the submit button was clicked
                annotation.status = Annotation.State.PENDING
            else:
                annotation.status = Annotation.State.IN_WORK
            annotation.save()
            return redirect('annot:gene_protein_detail', pk=gene_protein_id)
    else:
        form = AnnotationForm(instance=annotation)

    return render(request, 'annot/create_annotation.html', {'form': form, 'gene_protein': gene_protein, 'annotation': annotation})


# View to display a summary of annotations written/validated by a user
@login_required
def user_annotations_list_view(request):
    user = request.user

    # Check if the user is an annotator or validator
    # if not, redirect to profile page
    if not user.groups.filter(name__in=["Annotator", "Validator"]).exists():
        return redirect("annot:user_profile")

    # Fetch annotations written by the user
    in_work_annotations = Annotation.objects.filter(annotator=user, status=Annotation.State.IN_WORK)[:10]
    pending_annotations = Annotation.objects.filter(annotator=user, status=Annotation.State.PENDING)[:10]
    validated_annotations = Annotation.objects.filter(annotator=user, status=Annotation.State.VALIDATED)[:10]
    rejected_annotations = Annotation.objects.filter(annotator=user, status=Annotation.State.REJECTED)[:10]

    # Fetch annotations validated by the user (if user is validator)
    validated_by_user = []
    rejected_by_user = []
    if user.groups.filter(name="Validator").exists():
        validated_by_user = Annotation.objects.filter(validator=user, status=Annotation.State.VALIDATED)[:10]
        rejected_by_user = Annotation.objects.filter(validator=user, status=Annotation.State.REJECTED)[:10]

    context = {
        "in_work_count": Annotation.objects.filter(annotator=user, status=Annotation.State.IN_WORK).count(),
        "pending_count": Annotation.objects.filter(annotator=user, status=Annotation.State.PENDING).count(),
        "validated_count": Annotation.objects.filter(annotator=user, status=Annotation.State.VALIDATED).count(),
        "rejected_count": Annotation.objects.filter(annotator=user, status=Annotation.State.REJECTED).count(),
        "validated_by_user_count": Annotation.objects.filter(validator=user, status=Annotation.State.VALIDATED).count(),
        "rejected_by_user_count": Annotation.objects.filter(validator=user, status=Annotation.State.REJECTED).count(),
        "in_work_annotations": in_work_annotations,
        "pending_annotations": pending_annotations,
        "validated_annotations": validated_annotations,
        "rejected_annotations": rejected_annotations,
        "validated_by_user": validated_by_user,
        "rejected_by_user": rejected_by_user,
    }

    return render(request, "user/user_annotations.html", context)

# View to display all annotations annotations written/validated by a user, with a filter
@login_required
def annotations_list_view(request):
    user = request.user
    filter_param = request.GET.get("filter")

    # Base query for annotations visible to the user
    annotations = Annotation.get_visible_annotations(user)

    # Apply filtering based on the `filter` parameter
    if filter_param == "in_work":
        annotations = annotations.filter(annotator=user, status=Annotation.State.IN_WORK)
    elif filter_param == "pending":
        annotations = annotations.filter(annotator=user, status=Annotation.State.PENDING)
    elif filter_param == "validated":
        annotations = annotations.filter(annotator=user, status=Annotation.State.VALIDATED)
    elif filter_param == "rejected":
        annotations = annotations.filter(annotator=user, status=Annotation.State.REJECTED)
    elif filter_param == "validated_by_me":
        annotations = annotations.filter(validator=user, status=Annotation.State.VALIDATED)
    elif filter_param == "rejected_by_me":
        annotations = annotations.filter(validator=user, status=Annotation.State.REJECTED)

    # Paginate the filtered annotations
    paginator = Paginator(annotations, 50)
    page_number = request.GET.get("page")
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

#view to display list of genes with a validated annotation in a genome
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

#view to display list of genes wtih an in work annotation in a genome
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

#view to display list of see genes without annotation in a genome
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


def blast_search(request):
    default_program = 'blastn'
   
    
    if request.method == 'POST' : 
        form = BlastForm(request.POST)
        if form.is_valid():
            sequence = form.cleaned_data['sequence']
            database = request.POST.get('database')
            program = form.cleaned_data['program']

            task = BlastTask.objects.create(sequence=sequence,database=database,status='PENDING')

            thread = threading.Thread(target=run_blast_task,args=(task.id,sequence,database,program))
            thread.start()

            return redirect('annot:blast_status',task_id = task.id) #nouvelle vue pour suivre l'état
            

    else:
        id_seq = request.GET.get('id_seq','')
        program = request.GET.get('program',default_program)

        nucleotide_sequence = ""
        protein_sequence = ""
        sequence = ""


        if id_seq : 

            gene = get_object_or_404(Gene,pk=id_seq)
            prot = get_object_or_404(Protein,pk=id_seq)

            nucleotide_sequence = gene.nucleotide_sequence
            protein_sequence = prot.protein_sequence

            if program == 'blastn':
                sequence = nucleotide_sequence
                                
            if program == 'blastp':
                sequence = protein_sequence
                
            form = BlastForm(initial={'sequence':sequence, 'program':program})
        else :
            form = BlastForm(initial={'program':default_program})

    return render(request, "annot/submit_sequence.html", {"form": form,"nucleotide_sequence":nucleotide_sequence,"protein_sequence":protein_sequence})

def blast_status(request, task_id):
    """
    Vue pour afficher la page de suivi d'une requête BLAST.
    """
    return render(request, "annot/blast_status.html", {"task_id": task_id})

def get_task_status(request, task_id):
    """
    Vue API pour récupérer l'état d'une tâche BLAST.
    """
    task = get_object_or_404(BlastTask, id=task_id)
    return JsonResponse({"task_id": task.id, "status": task.status, "result": task.result if task.status == "SUCCESS" else None})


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
