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
from django.http import JsonResponse
from django.utils.timezone import now
import requests
import time
import json
from django.core.serializers.json import DjangoJSONEncoder
from django.core.paginator import Paginator
import re
from django.db.models import Q
from annot.utils import search_method
from .forms import (
    SignupForm,
    CustomUserUpdateForm,
    BlastForm,
    AnnotationForm,
    GenomeSearchForm,
)
from .models import (
    Annotation,
    GeneProtein,
    CustomUser,
    Genome,
    Chromosome,
    Gene,
    Protein,
)
from django.shortcuts import render

from .constants import AnnotationState

# view for the home page
def home_view(request):
    return render(request, "annot/home.html")


#####################################
# Views for registration and profile
#####################################
# view for the sign up page
def signup_view(request):
    # Handle the case where the user submits the form (POST request)
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            # Save the new user to the database
            user = form.save()
            # Log the user in after successful registration
            login(request, user)
            return redirect("annot:home")
    else:
        # Handle the case where the user simply accesses the signup page (GET request)
        form = SignupForm()
    return render(request, "registration/signup.html", {"form": form})


# View to display user profile
@login_required
def user_profile_view(request):
    user = request.user
    is_annotator_or_validator = user.groups.filter(
        name__in=["Annotator", "Validator"]
    ).exists()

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
    if request.method == "POST":
        form = PasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            form.save()
            update_session_auth_hash(
                request, form.user
            )  # Keep the user logged in after password change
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
@permission_required("app.add_annotation", raise_exception=True)
def create_or_edit_annotation(request, gene_protein_id):
    gene_protein = get_object_or_404(GeneProtein, id=gene_protein_id)

    # Fetch the user's annotation if it exists + ensure that annotation status is in_work
    annotation = Annotation.objects.filter(gene_protein=gene_protein, annotator=request.user, status__in=[AnnotationState.IN_WORK, AnnotationState.NOT_ANNOTATED]).first()

    # Redirect if no annotation is found
    if annotation and annotation.status == AnnotationState.PENDING:
        return redirect('annot:gene_protein_detail', pk=gene_protein_id)

    if request.method == "POST":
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
            return redirect("annot:gene_protein_detail", pk=gene_protein_id)
    else:
        form = AnnotationForm(instance=annotation)

    return render(
        request,
        "annot/create_annotation.html",
        {"form": form, "gene_protein": gene_protein, "annotation": annotation},
    )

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

        # Fetch Chromosomes
        chromosomes = Chromosome.objects.filter(genome=genome)

        validated_annotations = GeneProtein.objects.filter(
            id__in=Annotation.objects.filter(
                status=Annotation.State.VALIDATED
            ).values_list("gene_protein", flat=True),
            chrom__in=chromosomes,
        )

        in_work_annotations = GeneProtein.objects.filter(
            id__in=Annotation.objects.filter(
                status__in=[Annotation.State.IN_WORK, Annotation.State.PENDING]
            ).values_list("gene_protein", flat=True),
            chrom__in=chromosomes,
        )

        no_annotations = GeneProtein.objects.filter(chrom__in=chromosomes).exclude(
            id__in=Annotation.objects.exclude(
                status=Annotation.State.REJECTED
            ).values_list("gene_protein", flat=True)
        )

        context["validated_count"] = validated_annotations.count()
        context["in_work_count"] = in_work_annotations.count()
        context["no_annotation_count"] = no_annotations.count()
        # Pass genes as JSON to the template
        chromosomes = chromosomes.values_list("id", "end", "strand")
        context["chrom"] = list(map(list, chromosomes))
        return context


@login_required
def get_chromosome_segment(request, chromosome_id):
    """
    Vue API pour récupérer une portion de la séquence d'un chromosome.
    """
    start = int(request.GET.get("start"))
    end = int(request.GET.get("end"))
    chromosome = get_object_or_404(Chromosome, id=chromosome_id)

    start = max(0, int(start)) - 1
    end = min(len(chromosome.sequence), int(end)) + 1
    if end - start > 1000:
        return JsonResponse(
            {
                "id": chromosome.id,
                "sequence": "",
                "totalLength": len(chromosome.sequence),
            }
        )
    segment = chromosome.sequence[start:end]
    return JsonResponse(
        {
            "id": chromosome.id,
            "sequence": segment,
            "totalLength": len(chromosome.sequence),
        }
    )


@login_required
def get_genes(request, chromosome_id):
    genes = Gene.objects.filter(chrom_id=chromosome_id).values(
        "id", "start", "end", "strand"
    )
    return JsonResponse(list(genes), safe=False)


# view to display list of genes with a validated annotation in a genome
@login_required
def validated_genes_view(request, genome_id):
    genome = get_object_or_404(Genome, id=genome_id)
    chromosomes = Chromosome.objects.filter(genome=genome)
    validated_genes = Annotation.objects.filter(
        status=Annotation.State.VALIDATED, gene_protein__chrom__in=chromosomes
    )

    paginator = Paginator(validated_genes, 50)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)
    return render(
        request, "annot/gene_list.html", {"page_obj": page_obj, "genome": genome}
    )


# view to display list of genes wtih an in work annotation in a genome
@login_required
def in_work_genes_view(request, genome_id):
    genome = get_object_or_404(Genome, id=genome_id)
    chromosomes = Chromosome.objects.filter(genome=genome)
    in_work_genes = Annotation.objects.filter(
        status__in=[Annotation.State.IN_WORK, Annotation.State.PENDING],
        gene_protein__chrom__in=chromosomes,
    )

    paginator = Paginator(in_work_genes, 50)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)
    return render(
        request, "annot/gene_list.html", {"page_obj": page_obj, "genome": genome}
    )


# view to display list of see genes without annotation in a genome
@login_required
def no_annotation_genes_view(request, genome_id):
    genome = get_object_or_404(Genome, id=genome_id)
    chromosomes = Chromosome.objects.filter(genome=genome)
    no_annotation_genes = GeneProtein.objects.filter(chrom__in=chromosomes).exclude(
        id__in=Annotation.objects.exclude(status=Annotation.State.REJECTED).values_list(
            "gene_protein", flat=True
        )
    )

    paginator = Paginator(no_annotation_genes, 50)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)
    return render(
        request, "annot/gene_list.html", {"page_obj": page_obj, "genome": genome}
    )


BLAST_URL = "https://blast.ncbi.nlm.nih.gov/Blast.cgi"


def blast_search(request):
    if request.method == "POST":
        form = BlastForm(request.POST)
        if form.is_valid():
            sequence = form.cleaned_data["sequence"]
            database = form.cleaned_data["database"]

            # Soumission de la séquence
            params = {
                "CMD": "Put",
                "PROGRAM": "blastn",
                "DATABASE": database,
                "QUERY": sequence,
            }
            response = requests.post(BLAST_URL, data=params)
            if response.status_code == 200:
                rid = response.text.split("RID = ")[1].split("\n")[0].strip()

                # Attente des résultats
                while True:
                    status = check_blast_status(rid)
                    if status:
                        results = get_blast_results(rid)
                        return render(
                            request, "annot/results.html", {"results": results}
                        )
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

    print("Réponse brute de l'API:", response.text)

    return response.text


def genome_search_view(request):
    form = GenomeSearchForm(request.GET or None)
    results = None
    error_message = None

    if form.is_valid():
        sequence = form.cleaned_data.get("sequence", "")#.replace("%", "")
        output_type = form.cleaned_data["output_type"]
        species = form.cleaned_data.get("species", "")
        chromosome_id = form.cleaned_data.get("chromosome", "")
        gene_id = form.cleaned_data.get("gene", "")
        description = form.cleaned_data.get("description", "")
        transcript = form.cleaned_data.get("transcript", "")

        if output_type == "genome":
            query = Q()

            # Handle sequence search
            if sequence:
                if re.match(r"^[ATGCN]*$", sequence):  # Nucleotide sequence
                    query &= Q(chromosome__sequence__icontains=sequence)
                elif re.match(
                    r"^[ACDEFGHIKLMNPQRSTVWY]*$", sequence
                ):  # Protein sequence
                    genome_ids = Protein.objects.filter(
                        protein_sequence__icontains=sequence
                    ).values_list("chrom__genome__id", flat=True)
                    query &= Q(id__in=genome_ids)

            # Apply additional filters
            if species:
                query &= Q(species__icontains=species)
            if chromosome_id:
                query &= Q(chromosome__id__icontains=chromosome_id)
            if gene_id:
                # Filter genomes based on genes from the Annotation model
                genome_ids = Annotation.objects.filter(
                    geneSymbol__icontains=gene_id
                ).values_list("gene_protein__chrom__genome__id", flat=True)
                query &= Q(id__in=genome_ids)

            if description:
                query &= Q(
                    chromosome__geneprotein__annotation__description__icontains=description
                )
            if transcript:
                transcript_genome_ids = Annotation.objects.filter(
                    gene_protein__id__icontains=transcript
                ).values_list("gene_protein__chrom__genome__id", flat=True)
                query &= Q(id__in=transcript_genome_ids)
            # Results ...
            results = Genome.objects.filter(query).distinct()
            results = [{"id": genome.id, "type": "Genome"} for genome in results]

        elif output_type == "gene_protein":
            sequence = "".join(sequence.split())  # Remove newlines/spaces
            search_type = search_method(sequence)

            sequence = sequence.replace("%", "")  # remove % if it is provided
            # Identify if it's DNA or protein
            is_dna = bool(re.match(r"^[ATGCN]+$", sequence))
            is_protein = bool(re.match(r"^[ACDEFGHIKLMNPQRSTVWY]+$", sequence))

            gene_query = Q()
            protein_query = Q()
            annotation_query = Q()
            gene_results = []
            protein_results = []

            # Handle sequence search : in case chromosome and gene_id are also provided or not
            if sequence:
                if is_dna:
                    match search_type:
                        case "motif":
                            gene_query &= Q(nucleotide_sequence__icontains=sequence)
                        case "start":
                            gene_query &= Q(nucleotide_sequence__istartswith=sequence)
                        case "end":
                            gene_query &= Q(nucleotide_sequence__iendswith=sequence)
                        case "exact":
                            gene_query &= Q(nucleotide_sequence__iexact=sequence)
                    #gene_query &= Q(nucleotide_sequence__icontains=sequence)
                elif is_protein:
                    match search_type:
                        case "motif":
                            protein_query &= Q(protein_sequence__icontains=sequence)
                        case "start":
                            protein_query &= Q(protein_sequence__istartswith=sequence)
                        case "end":
                            protein_query &= Q(protein_sequence__iendswith=sequence)
                        case "exact":
                            protein_query &= Q(protein_sequence__iexact=sequence)
                    #protein_query &= Q(protein_sequence__icontains=sequence)
                else:
                    error_message = "Invalid sequence format: must be DNA (ATGCN) or protein (ACDEFGHIKLMNPQRSTVWY)."
                    return render(
                        request,
                        "annot/genome_search.html",
                        {
                            "form": form,
                            "results": None,
                            "error_message": error_message,
                        },
                    )

                # Apply other filters search
                if chromosome_id and gene_id:
                    # Finding IDs of GeneProtein related to geneSymbol
                    relevant_gene_ids = Annotation.objects.filter(
                        Q(geneSymbol__icontains=gene_id),
                        Q(gene_protein__chrom__id=chromosome_id),
                    ).values_list("gene_protein__id", flat=True)

                    if relevant_gene_ids.exists():
                        gene_query &= Q(
                            chrom__id=chromosome_id, id__in=relevant_gene_ids
                        )
                        protein_query &= Q(
                            chrom__id=chromosome_id, id__in=relevant_gene_ids
                        )
                        annotation_query &= Q(gene_protein__id__in=relevant_gene_ids)
                    else:
                        print(
                            "No matching gene found in Annotation for this chromosome."
                        )
                # if Chromosome id alone is provided
                elif chromosome_id:
                    relevant_gene_ids = Annotation.objects.filter(
                        Q(geneSymbol__icontains=gene_id),
                        Q(gene_protein__chrom__id=chromosome_id),
                    ).values_list("gene_protein__id", flat=True)

                    if relevant_gene_ids.exists():
                        gene_query &= Q(
                            chrom__id=chromosome_id, id__in=relevant_gene_ids
                        )
                        protein_query &= Q(
                            chrom__id=chromosome_id, id__in=relevant_gene_ids
                        )
                        annotation_query &= Q(gene_protein__id__in=relevant_gene_ids)
                    else:
                        print(
                            "No matching gene found in Annotation for this chromosome."
                        )
            # if there's not a sequence but chromosome and gene ids are provided
            elif chromosome_id and gene_id:
                # Finding IDs of GeneProtein related to geneSymbol
                relevant_gene_ids = Annotation.objects.filter(
                    Q(geneSymbol__icontains=gene_id),
                    Q(gene_protein__chrom__id=chromosome_id),
                ).values_list("gene_protein__id", flat=True)

                if relevant_gene_ids.exists():
                    print(
                        f"Matching gene IDs from Annotation: {list(relevant_gene_ids)}"
                    )
                    gene_query &= Q(chrom__id=chromosome_id, id__in=relevant_gene_ids)
                    protein_query &= Q(
                        chrom__id=chromosome_id, id__in=relevant_gene_ids
                    )
                    annotation_query &= Q(gene_protein__id__in=relevant_gene_ids)
                else:
                    print("No matching gene found in Annotation for this chromosome.")

            elif chromosome_id:
                gene_query &= Q(chrom__id=chromosome_id)
                protein_query &= Q(chrom__id=chromosome_id)
                annotation_query &= Q(gene_protein__chrom__id=chromosome_id)
            elif gene_id:
                gene_symbol_query = Q(geneSymbol__icontains=gene_id)

                if chromosome_id:  # if chromosome_id is provided with gene_id
                    gene_symbol_query &= Q(gene_protein__chrom__id=chromosome_id)
                relevant_gene_ids = Annotation.objects.filter(
                    gene_symbol_query
                ).values_list("gene_protein__id", flat=True)

                if relevant_gene_ids.exists():
                    gene_query &= Q(id__in=relevant_gene_ids)
                    protein_query &= Q(id__in=relevant_gene_ids)
                    annotation_query &= Q(gene_protein__id__in=relevant_gene_ids)
                else:
                    print("No matching gene found in Annotation for this chromosome.")

            if transcript:
                annotation_query &= Q(gene_protein__id__icontains=transcript)

            # Apply description filter
            if description:
                annotation_query &= Q(description__icontains=description)

            # Filter Annotations
            annotations = (
                Annotation.objects.filter(annotation_query)
                .select_related("gene_protein")
                .distinct()
            )
            relevant_ids = annotations.values_list("gene_protein__id", flat=True)

            # Filter Genes and Proteins even if no sequence is provided
            if not sequence:
                gene_results = Gene.objects.filter(
                    gene_query | Q(id__in=relevant_ids)
                ).distinct()
                protein_results = Protein.objects.filter(
                    protein_query | Q(id__in=relevant_ids)
                ).distinct()
            elif is_dna:
                gene_results = Gene.objects.filter(
                    gene_query & Q(id__in=relevant_ids)
                ).distinct()
            elif is_protein:
                protein_results = Protein.objects.filter(
                    protein_query & Q(id__in=relevant_ids)
                ).distinct()

            # Collect unique IDs from both gene and protein results
            unique_ids = set(g.id for g in gene_results) | set(
                p.id for p in protein_results
            )

            # Convert them into a single list of results
            results = [
                {"id": unique_id, "type": "Gene/Protein"} for unique_id in unique_ids
            ]

    if results:
        return render(request, "annot/search_results.html", {"results": results})
    else:
        if request.GET:
            error_message = "No results found. Try refining your search criteria."
        else:
            error_message = None  # No error message on first page load

        return render(
            request,
            "annot/genome_search.html",
            {"form": form, "error_message": error_message},
        )
