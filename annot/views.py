import re
from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import CreateView, DetailView
from django.views.generic.edit import UpdateView
from django.urls import reverse_lazy
from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash, get_user, authenticate
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.forms import PasswordChangeForm 
from django.contrib.auth.models import Group
from django.http import HttpResponseForbidden, JsonResponse,HttpResponse
from django.utils.timezone import now
from django.db.models import Q 
from urllib.parse import urlencode
from django.core.mail import send_mail
from annot. tasks import run_blast_task 
from django.shortcuts import render
from .constants import AnnotationState
import requests
import threading
import time
import json
from django.core.serializers.json import DjangoJSONEncoder
from django.core.paginator import Paginator
import re
import csv
from django.http import HttpResponse
from annot.utils import search_method
from django.forms.models import model_to_dict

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
    BlastTask
)


def confirm_logout(request):
    if request.method == "POST":
        return render(request, "registration/confirm_logout.html")
# view for the home page
def home_view(request):
    return render(request, "annot/home.html")


#####################################
# Views for login,  registration and profile
#####################################
# view for the sign up page
def signup_view(request):
    # Handle the case where the user submits the form (POST request)
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)  # Delay saving to set the password correctly
            user.set_password(form.cleaned_data["password1"])  # Set the password securely
            user.save()  # Save the user with the assigned role and group

            # Ensure the user is authenticated
            user = authenticate(email=form.cleaned_data["email"], password=form.cleaned_data["password1"])

            if user is not None:
                login(request, user)  # Log in the user immediately after signup

                # Force update user permissions
                user = get_user(request)  # Get the currently logged-in user
                user.user_permissions.clear()  # Clear permission cache
                user = CustomUser.objects.get(pk=user.pk)  # Reload user from the database
                request.user.refresh_from_db()  # Refresh the session user

                return redirect("annot:home")  # Redirect to home page after signup
    else:
        # Handle the case where the user simply accesses the signup page (GET request)
        form = SignupForm()
    return render(request, "registration/signup.html", {"form": form})

def login_view(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")

        user = authenticate(request, email=email, password=password)
        if user is not None:
            login(request, user)

            #Force permissions to refresh after login
            user.refresh_from_db()

            return redirect("annot:home")
        else:
            messages.error(request, "Invalid email or password")

    return render(request, "annot:registration/login.html")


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



def update_user_profile(request):
    """
    View to update the user's profile, including their role and associated group.
    """
    if request.method == "POST":
        form = CustomUserUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save(commit=False)
            old_role = user.role
            new_role = form.cleaned_data['role']

            if old_role != new_role:
                # Remove the user from all groups
                user.groups.clear()

                # Add the user to the new group
                new_group, _ = Group.objects.get_or_create(name=new_role.capitalize())
                user.groups.add(new_group)

                # Force permissions refresh
                user.user_permissions.clear()
                for perm in new_group.permissions.all():
                    user.user_permissions.add(perm)

            user.save()  # Save changes

            # Reload user permissions and groups after role change
            request.user.refresh_from_db()  

            messages.success(request, "Your profile has been updated successfully!")
            return redirect("annot:user_profile")
        else:
            messages.error(request, "There was an error updating your profile.")
    else:
        form = CustomUserUpdateForm(instance=request.user)

    return render(request, "user/profile_update.html", {"form": form})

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
# Views for genomes 
#####################################

#view to display the list of genomes
@login_required
def genome_list_view(request):
    genomes = Genome.objects.all()
    return render(request, "annot/genome_list.html", {"page_obj": genomes})

# View to display informations about a genome
class GenomeDetailView(LoginRequiredMixin, DetailView):
    model = Genome
    template_name = "annot/genome_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        genome = self.object

        # Get stats for the genes
        context["gene_counts"] = GeneProtein.get_gene_counts_by_status(genome)
        # Fetch Chromosomes
        chromosomes = Chromosome.objects.filter(genome=genome)
       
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


#####################################
# Views for genes/protein
#####################################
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
        genes_rejected_or_not_annotated = GeneProtein.objects.filter_by_genome_and_annotation(genome, status=[0, 4, 5, 6])
        genes = genes_with_no_annotation | genes_rejected_or_not_annotated
    else:
        genes = GeneProtein.objects.filter(chrom__genome=genome)

    paginator = Paginator(genes.order_by('id'), 50)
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
        current_status = geneprotein.current_status
        context["gene"] = Gene.objects.get(id=geneprotein.id)
        context["protein"] = Protein.objects.get(id=geneprotein.id)

        context["annotation"] = geneprotein.current_annotation

        # if there isn't any annotation (status EMPTY), or it is REJECTED or ABANDONED, and no one is working on it
        context["no_annotation"] = current_status in [AnnotationState.EMPTY, AnnotationState.ABANDONED, AnnotationState.REJECTED, AnnotationState.DEFERRED]
        # if the current annotation is empty
        context["empty_annot"] = current_status == AnnotationState.EMPTY
        #if a geneprotein has the status NOT_ANNOTATED, but has been assigned to someone
        context["assigned_annot"] = current_status == AnnotationState.NOT_ANNOTATED
        #if inprogress annot = PENDING or IN_WORK, the annotator can see it
        context["inprogress_annot"] = (current_status == AnnotationState.IN_WORK )| (current_status == AnnotationState.PENDING)
        #if an annotation is pending, validator can access it
        context["pending_annot"] = current_status == AnnotationState.PENDING
         #if an validated annotation exists, every users can see it
        context["validated_annot"] = current_status == AnnotationState.VALIDATED
        # the annotator has submit a defer request
        context["defer_request"] = geneprotein.current_annotation.is_defer_request == True
        # if the annotation has been deferred
        context["deferred_annot"] = current_status == AnnotationState.DEFERRED
        context["comment"] = geneprotein.current_annotation.annotation_comment

        #if user is a reader, he can only see validated annotation
        context["is_reader"] = user.groups.filter(name="Reader").exists()
        #if user is an annotator or validator, he can have information on the annotation history
        context["is_annotator_validator"] = user.groups.filter(name="Annotator").exists() | user.groups.filter(name="Validator").exists()
        #if user is an validator, he can have information on pending annotations
        context["is_validator"] = user.groups.filter(name="Validator").exists()
        #if user is a reader, he can only see validated annotation
        context["is_annot"] = user.groups.filter(name="Annotator").exists()

        #if the annotation is in_work/pending and the user wrote it, he can see it
        context["users_annot"] = geneprotein.current_annotation.annotator == user if current_status is not None else None
        
        #get BlastTask
        context["blast_tasks"] = BlastTask.objects.filter(id_seq=geneprotein.id)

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
        # verify if the annotation is corectly assigned to the gene in the URL 
        gene_protein = get_object_or_404(GeneProtein, id=self.kwargs["gene_protein_id"])
        return get_object_or_404(Annotation, id=self.kwargs["annotation_id"], gene_protein=gene_protein)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        annotation = self.object
        user = self.request.user
        gene_protein = annotation.gene_protein #make sure that the gene_id in the url is the same ?
        context["gene_protein"] = gene_protein
        context["gene"] = Gene.objects.get(id=gene_protein.id)
        context["protein"] = Protein.objects.get(id=gene_protein.id)

        
        # if the annotation comes from the initial loading
        context["initial"] = (annotation.annotator == None) & (annotation.status == AnnotationState.VALIDATED)

        #if the annotation is empty or NOT_ANNOTATED (assigned but not started)
        empty = annotation.status == AnnotationState.EMPTY
        assigned = annotation.status == AnnotationState.NOT_ANNOTATED
        context["empty"] = assigned | empty
        # if the annotation is VALIDATED
        validated = annotation.status == AnnotationState.VALIDATED
        context["validated"] = validated
        # if the annotation is REJECTED 
        rejected = annotation.status == AnnotationState.REJECTED
        context["rejected"] = rejected
        # if the annotation is IN_WORK
        in_work = annotation.status == AnnotationState.IN_WORK
        context["in_work"] = in_work
        # if the annotation is PENDING (submited, waiting for validation)
        pending = annotation.status == AnnotationState.PENDING
        context["pending"] = pending
        # if the annotation is ABANDONED 
        abandoned = annotation.status == AnnotationState.ABANDONED
        context["abondoned"]  = abandoned
        # the annotator has submit a defer request
        context["defer_request"] = annotation.is_defer_request == True
        # if the annotation is DEFERED
        deferred = annotation.status == AnnotationState.DEFERRED
        context["deferred"] = deferred
        # if the annotation has been submited (and is PENDING, VALIDATED, REJECTED or DEFERRED)
        context["submited"] = pending| validated | rejected | deferred
        #if the annotation is done (VALIDATED, REJECTED, ABANDONED or DEFERRED)
        done = rejected | validated | abandoned | deferred


        #if user is a reader, he can only see validated annotation
        #if user is an annotator or validator, he can have information on the rejected/abondoned annotation
        is_annotator_validator = user.groups.filter(name="Annotator").exists() | user.groups.filter(name="Validator").exists()
        context["is_annotator_validator"] = is_annotator_validator
        #if user is an validator, he can have information on pending annotations
        is_validator = user.groups.filter(name="Validator").exists()

        #if the user wrote the annotation, he can see it
        users_annot = (annotation.annotator == user) & (is_annotator_validator)
        context["users_annot"] = users_annot
        context["users_annot_but_empty"] = users_annot & assigned
        #if the user is a validator and the annotation in pending, he can see and validate it
        can_validate = pending & is_validator 
        context["can_validate"] = can_validate 
        # if is an annotator or validator, he can have information on the rejected/abondoned annotation
        context["can_see_annot"] = users_annot | can_validate | (is_annotator_validator & done)

        return context


@login_required
@permission_required("annot.add_annotation", raise_exception=True)
def create_annotation(request, gene_protein_id):
    user = request.user
    gene_protein = get_object_or_404(GeneProtein, id=gene_protein_id)
    # Vérifier si l'utilisateur a atteint le max de séquences
    if user.get_number_of_annotation() >= user.max_sequences:
        message = "You already have the maximum allowed sequences."
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"success": False, "message": message})
        #messages.error(request, message)
        return render(request, "annot/gene_protein_detail.html", {"object": gene_protein})

    # Vérifier si le statut du gène permet l'annotation
    if gene_protein.current_status not in [AnnotationState.EMPTY, AnnotationState.REJECTED, AnnotationState.ABANDONED, AnnotationState.DEFERRED]:
        message = "You cannot annotate this gene due to its current status."
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"success": False, "message": message})
        #messages.error(request, message)
        return render(request, "annot/gene_protein_detail.html", {"object": gene_protein})

    if request.method == "GET":
        form = AnnotationForm()
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "form": form.as_p(),  # On retourne le formulaire sous forme HTML pour Ajax
                "gene": model_to_dict(gene_protein),
                "redirect_url": f"/gene/{gene_protein_id}/annotation/create"
            })
        return render(request, "annot/annotation_create.html", {"form": form, "gene": gene_protein})
    
    # Si la requête est POST, on traite le formulaire
    if request.method == "POST":
        form = AnnotationForm(request.POST)
        if form.is_valid():
            annotation = form.save(commit=False)
            annotation.gene_protein = gene_protein
            annotation.annotator = request.user
            annotation.created_at = now()
            annotation.status = AnnotationState.IN_WORK
            annotation.save()

            message = "Annotation created successfully!"
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                # Réponse JSON en cas de succès via Ajax
                return JsonResponse({
                    "success": True,
                    "message": message,
                    "redirect_url": f"/annot/annotation_detail/{gene_protein_id}/{annotation.id}"
                })
            
            #messages.success(request, message)
            return redirect("annot:annotation_detail", gene_protein_id, annotation.id)
        else:
            # Si le formulaire est invalide, retourner une erreur Ajax ou un message
            message = "There was an error in the form submission."
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"success": False, "message": message})
            #messages.error(request, message)   
    return render(request, "annot/annotation_create.html", {"form": form, "gene": gene_protein})


@login_required
@permission_required("annot.add_annotation", raise_exception=True)
def edit_annotation(request, gene_protein_id, annotation_id):
    """
    View to edit an existing annotation.
    Only the original annotator can edit an annotation in IN_WORK or NOT_ANNOTATED status.
    """
    annotation = get_object_or_404(Annotation, id=annotation_id, gene_protein__id=gene_protein_id)
    blast_tasks = BlastTask.objects.filter(id_seq = gene_protein_id)
    
    # Ensure the user is the annotator and the annotation is in an editable state
    if annotation.annotator != request.user:
        messages.error(request, "You do not have permission to edit this annotation.")
        return redirect("annot:annotation_detail",gene_protein_id=gene_protein_id,  annotation_id=annotation.id)
    
    if annotation.status not in [AnnotationState.IN_WORK, AnnotationState.NOT_ANNOTATED]:
        messages.error(request, "This annotation cannot be edited.")
        return redirect("annot:annotation_detail",gene_protein_id=gene_protein_id, annotation_id=annotation.id)
    
    if request.method == "POST":
        form = AnnotationForm(request.POST, instance=annotation)
        if form.is_valid():
            annotation = form.save(commit=False)
            if annotation.status == AnnotationState.NOT_ANNOTATED:
                annotation.status = AnnotationState.IN_WORK  # Change status to IN_WORK
                annotation.created_at = now()  # Update creation timestamp
                annotation.gene_protein.update_current_annotation()
            annotation.save()
            messages.success(request, "Annotation updated successfully!")
            return redirect("annot:annotation_detail",gene_protein_id=gene_protein_id, annotation_id=annotation.id)
    else:
        form = AnnotationForm(instance=annotation)
    
    return render(request, "annot/annotation_edit.html", {"form": form, "annotation": annotation, "gene_protein_id":gene_protein_id, "blast_tasks":blast_tasks})

@login_required
def submit_annotation(request, gene_protein_id, annotation_id):
    annotation = get_object_or_404(Annotation, id=annotation_id, gene_protein__id=gene_protein_id)

    # verification is the user is annotator and annotation is pending 
    if annotation.annotator != request.user:
        messages.error(request, "You do not have permission to submit this annotation.")
        return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)

    if annotation.status != AnnotationState.IN_WORK:
        messages.error(request, "Only annotations in progress can be submitted.")
        return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)

    # Verify if all required fields are filled
    required_fields = ["gene", "geneBiotype", "description"]
    for field in required_fields:
        if not getattr(annotation, field).strip():  # Verify that the field is not empty
            messages.error(request, "Please fill in all required fields before submitting.")
            return redirect("annot:edit_annotation", gene_protein_id=gene_protein_id, annotation_id=annotation_id)

    # update time of submission
    annotation.status = AnnotationState.PENDING
    annotation.submission_time = now()
    annotation.save()

    # update gene status
    annotation.gene_protein.update_current_annotation()

    messages.success(request, "Annotation successfully submitted for validation.")
    return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)

@login_required
def refuse_annotation(request, gene_protein_id, annotation_id):
    annotation = get_object_or_404(Annotation, id=annotation_id, gene_protein__id=gene_protein_id)
    
    if annotation.annotator != request.user or annotation.status != AnnotationState.NOT_ANNOTATED:
        messages.error(request, "You cannot decline this annotation.")
        return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)
    
    if request.method == "POST":
        annotation.delete()
        Annotation.objects.create(gene_protein=annotation.gene_protein, status=AnnotationState.EMPTY)
        messages.success(request, "You have decline to annotate this gene.")
        return redirect("annot:gene_protein_detail", gene_protein_id)
    
    return render(request, "annot/annotation_refuse.html", {"annotation": annotation})

@login_required
def abandon_annotation(request, gene_protein_id, annotation_id):
    annotation = get_object_or_404(Annotation, id=annotation_id, gene_protein__id=gene_protein_id)
    
    if annotation.annotator != request.user or annotation.status not in [AnnotationState.NOT_ANNOTATED, AnnotationState.IN_WORK]:
        messages.error(request, "You cannot withdraw this annotation.")
        return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)
    
    if request.method == "POST":
        comment = request.POST.get("abandon_comment", "").strip()
        if not comment:
            messages.error(request, "You must provide a reason for withdrawing this annotation.")
            return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)
        
        annotation.status = AnnotationState.ABANDONED
        annotation.annotation_comment = comment
        annotation.validation_time = now()
        annotation.save()
        messages.warning(request, "You have withdraw this annotation.")
        return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)
    
    return render(request, "annot/annotation_abandon.html", 
                  { "annotation": annotation,
    "existing_comment": annotation.annotation_comment })

@login_required
def defer_annotation(request, gene_protein_id, annotation_id):
    annotation = get_object_or_404(Annotation, id=annotation_id, gene_protein__id=gene_protein_id)
    
    if annotation.annotator != request.user or annotation.status not in [AnnotationState.NOT_ANNOTATED, AnnotationState.IN_WORK]:
        messages.error(request, "You cannot defer this annotation.")
        return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)
    
    if request.method == "POST":
        comment = request.POST.get("defer_comment", "").strip()
        if not comment:
            messages.error(request, "You must provide a reason for deferring this annotation.")
            return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)
        
        annotation.status = AnnotationState.PENDING
        annotation.is_defer_request = True
        annotation.annotation_comment = comment
        annotation.submission_time = now()
        annotation.save()
        messages.info(request, "Your annotation defer request has been submitted.")
        return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)
    
    return render(request, "annot/annotation_defer.html", {"annotation": annotation})


@login_required
@permission_required('annot.validate_annotation', raise_exception=True)
def assess_annotation(request, gene_protein_id, annotation_id):
    annotation = get_object_or_404(Annotation, id=annotation_id, gene_protein__id=gene_protein_id)

    # Verify that annotator is validator , that he's not annotator and that annotation is pending
    if annotation.annotator == request.user:
        messages.error(request, "You do not have permission to assess this annotation.")
        return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)

    if annotation.status != AnnotationState.PENDING:
        messages.error(request, "Only annotations submited can be assesed.")
        return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)

    if request.method == "POST":
        action = request.POST.get("action")   # "validate", "reject", "confirm_defer" or "reject_defer"
        comment = request.POST.get("validation_comment", "").strip() 

        if action == "validate":
            annotation.status = AnnotationState.VALIDATED
            send_mail("BACT-O-MATIC: Annotation validated",
                    f"Hello {annotation.annotator.first_name},\n\nYour annotation for the gene : {annotation.gene_protein.id} has been validated by {request.user.first_name}.\n\nBest regards,\nBACT-O-MATIC",
                    "bact.o.matic@gmail.com",
                    [annotation.annotator.email],
                    fail_silently=False )
            messages.success(request, "Annotation has been validated successfully.")
        
        elif action == "reject":
            annotation.status = AnnotationState.REJECTED
            send_mail("BACT-O-MATIC: Annotation rejected",
                f"Hello {annotation.annotator.first_name},\n\nYour annotation for the gene {annotation.gene_protein.id} has been rejected by {request.user.first_name}.\n\nBest regards,\nBACT-O-MATIC",
                "bact.o.matic@gmail.com",
                [annotation.annotator.email],
                fail_silently=False)
            messages.warning(request, "Annotation has been rejected.")

            # Create a new annotation for the same gene and annotator
            new_annotation = Annotation.objects.create(
                gene_protein=annotation.gene_protein,
                annotator=annotation.annotator,
                status=AnnotationState.NOT_ANNOTATED
            )
            messages.info(request, f"A new annotation for this gene has been assigned to {annotation.annotator}.")
       
        elif action == "confirm_defer":
            annotation.status = AnnotationState.DEFERRED
            send_mail("BACT-O-MATIC: Annotation deferred",
                    f"Hello {annotation.annotator.first_name},\n\nYour defer request of annotation for the gene : {annotation.gene_protein.id} has been validated by {request.user.first_name}.\n\nBest regards,\nBACT-O-MATIC",
                    "bact.o.matic@gmail.com",
                    [annotation.annotator.email],
                    fail_silently=False )
            messages.info(request, "Annotation defer request has been confirmed.")

        elif action == "reject_defer":
            annotation.status = AnnotationState.REJECTED
            messages.info(request, "Annotation defer request has been rejected.")
            send_mail("BACT-O-MATIC: Annotation deferred",
                    f"Hello {annotation.annotator.first_name},\n\nYour defer request of annotation for the gene : {annotation.gene_protein.id} has been rejected by {request.user.first_name}.\n\nBest regards,\nBACT-O-MATIC",
                    "bact.o.matic@gmail.com",
                    [annotation.annotator.email],
                    fail_silently=False )
            messages.info(request, "Annotation defer request has been rejected.")

            # Create a new empty annotation for the same gene 
            new_annotation = Annotation.objects.create(
                gene_protein=annotation.gene_protein,
                status=AnnotationState.EMPTY
            )



        else:
            messages.error(request, "Invalid action.")
            return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)

        annotation.validator = request.user
        annotation.validation_comment = comment  # adding comment 
        annotation.validation_time = now()  # save date and time of validation
        annotation.save()
        annotation.gene_protein.update_current_annotation()

        return redirect("annot:annotation_detail", gene_protein_id=gene_protein_id, annotation_id=annotation_id)

    return render(request, "annot/annotation_assess.html", {"gene_protein_id":gene_protein_id, "annotation": annotation})


# View to display annotations linked to a gene (except EMPTY ones)
# only visible to user with can_see_hisory_annotation permission = Annotator or Validator
@login_required
@permission_required('annot.see_hisory_annotation', raise_exception=True)
def gene_annotation_list_view(request, gene_protein_id):
    annotations = Annotation.objects.filter_by_gene(gene_protein_id, [0,1,2,3,4,5,7]).order_by('created_at')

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
    is_reader = user.groups.filter(name="Reader").exists()
    # retrieve the annotations for user 
    annotations = Annotation.get_user_annotations(user)

    # Calculer les aperçus pour chaque catégorie
    previews = {key: value[:10] for key, value in annotations.items()}

    # Calculate the total for each category
    totals = {key: value.count() for key, value in annotations.items()}

    return render(request, "annot/user_annotation.html", {
        "previews": previews,
        "totals": totals,
        "is_reader" : is_reader,
    })

@login_required
def user_annotation_pick_view(request):
    # Display the list of sequences that a user cna choose to annotate

    user = request.user

    geneproteins = GeneProtein.get_user_geneproteins(user)

    previews = {key: value[:10] for key, value in geneproteins.items()}
    totals = {key: value.count() for key, value in geneproteins.items()}
    return render(request,"annot/annotation_pick.html",{ "previews": previews, "totals": totals})

# View to display available genes for annotation by a user     
def user_gene_list_view(request,filter_type):
    user = request.user
    user_geneproteins = GeneProtein.get_user_geneproteins(user)  # Récupère toutes les catégories

    # Retrieve only target variables
    allowed_categories = ["empty", "deferred", "abandoned_by_me", "abandoned_by_others"]

    if filter_type in allowed_categories:
        gene_protein = user_geneproteins.get(filter_type, GeneProtein.objects.none()).order_by("id")
    else:
        gene_protein = GeneProtein.objects.none()  # Par défaut, aucun résultat
    
    # Paginate the filtered annotations
    paginator = Paginator(gene_protein, 50)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "annot/user_gene_list.html", {"page_obj": page_obj})

    

# View to display annotations written/validated by a user filtered by annotation status
def user_annotation_list_view(request, filter_type):
    user = request.user
    # Filtrer les annotations selon le type demandé
    if filter_type == "assigned":
        annotations = Annotation.objects.annotated_by_user(user, [0])
    elif filter_type == "in_progress":
        annotations = Annotation.objects.annotated_by_user(user, [1])
    elif filter_type == "pending":
        annotations = Annotation.objects.annotated_by_user(user, [2])
    elif filter_type == "validated":
        annotations = Annotation.objects.annotated_by_user(user, [3])
    elif filter_type == "rejected":
        annotations = Annotation.objects.annotated_by_user(user, [4])
    elif filter_type == "validated_by_me":
        annotations = Annotation.objects.validated_by_user(user, [3])
    elif filter_type == "rejected_by_me":
        annotations = Annotation.objects.validated_by_user(user, [4])
    elif filter_type == "pending_validation":
        annotations = Annotation.objects.filter_by_status([2]) \
        .exclude(id__in=Annotation.objects.annotated_by_user(user, [2]).values_list('id', flat=True))
    elif filter_type == "deferred":
        annotations = Annotation.objects.annotated_by_user(user, [7])
    else:
        annotations = Annotation.objects.none()


    # Paginate the filtered annotations
    paginator = Paginator(annotations, 50)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "annot/annotation_list.html", {"page_obj": page_obj})

# API view to request a new sequence for annotation
@login_required
def request_annotation(request):
    user = request.user

    if user.role in ["annotator", "validator"]:
        annotations_assigned = Annotation.objects.filter(annotator=user,
                                                        status__in=[AnnotationState.IN_WORK,AnnotationState.PENDING,AnnotationState.NOT_ANNOTATED]).count()
        if annotations_assigned >= user.max_sequences:
            return JsonResponse({"success": False, "message": "You already have the maximum allowed sequences."})
        else:
            user.assign_annotation()
            return JsonResponse({"success": True, "message": "New sequences assigned!"})

    return JsonResponse({"success": False, "message": "You are not authorized to request sequences."})


#####################################
# Views for BLAST
##################################### 

@login_required
def blast_search(request):
    default_program = 'blastn'
    error_message = ""

    nucleotide_sequence = ""
    protein_sequence = ""
    sequence = ""
    id_seq = None
    id_seq = request.GET.get('id_seq',None)

    if request.method == 'POST':
        form = BlastForm(request.POST)
        if form.is_valid():
            sequence = form.cleaned_data['sequence']
            database = request.POST.get('database')
            program = form.cleaned_data['program']
        
            type_seq = 'NUCLEOTIDE' if program == 'blastn' else 'PROTEIN'
            

            # Create new BlastTask
            task = BlastTask.objects.create(
                id_seq=id_seq,
                type_seq = type_seq,
                database=database,
                status='PENDING',
                program = program
            )

            thread = threading.Thread(target=run_blast_task, args=(task.id, sequence, database, program))
            thread.start()

            return redirect('annot:blast_status', task_id=task.id)
        else:
            error_message = "⚠️ Invalid input! Please check your sequence and try again."
    else:
        id_seq = request.GET.get('id_seq', '')
        program = request.GET.get('program', default_program)

        if id_seq:
            gene = Gene.objects.filter(pk=id_seq).first()
            protein = Protein.objects.filter(pk=id_seq).first()

            nucleotide_sequence = gene.nucleotide_sequence if gene else ""
            protein_sequence = protein.protein_sequence if protein else ""

            sequence = nucleotide_sequence if program == 'blastn' else protein_sequence

        form = BlastForm(initial={'sequence': sequence, 'program': program})

    return render(request, "annot/submit_sequence.html", {
        "form": form,
        "nucleotide_sequence": nucleotide_sequence,
        "protein_sequence": protein_sequence,
        "error_message": error_message,
    })

def blast_status(request, task_id):
    """
    View to display the tracking page for a BLAST request.
    """
    return render(request, "annot/blast_status.html", {"task_id": task_id})

def get_task_status(request, task_id):
    """
    API view to retrieve the status of a BLAST job.
    """
    task = get_object_or_404(BlastTask, id=task_id)
    return JsonResponse({"task_id": task.id, "status": task.status, "result": task.result if task.status == "SUCCESS" else None})

def dowload_blast_result(request,task_id):
    task = get_object_or_404(BlastTask,id=task_id)
    if task.status == "SUCCESS":
        response = HttpResponse(task.result,content_type='text/plain')
        response['Content-Disposition'] = f'attachment; filename="blast_results_{task_id}.txt"'
        return response
    else:
        return HttpResponse("Results are not ready yet. Please wait.",status=400)

def blast_result_view(request, id_seq):
    blast_tasks = BlastTask.objects.filter(id_seq=id_seq)
    program = request.GET.get('program', None)  
    database = request.GET.get('database', None)  
    if program and database:
        selected_blast_task = blast_tasks.filter(program=program, database=database).first()
    else:
        selected_blast_task = blast_tasks.first()

    return render(request, 'annot/blast_result.html', {
        'blast_tasks': blast_tasks,
        'selected_blast_task': selected_blast_task
    })
#####################################
# Views for Search
##################################### 
# view to search into the database for information provided by the user
@login_required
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

                search_type = search_method(sequence)
                sequence = sequence.replace("%", "")  # remove % if it is provided
                squery = Q()

                is_dna = bool(re.match(r"^[ATGCN]+$", sequence))
                is_protein = bool(re.match(r"^[ACDEFGHIKLMNPQRSTVWY]+$", sequence))

                if is_dna:  # Nucleotide sequence

                    match search_type:
                        case "motif":
                            squery &= Q(nucleotide_sequence__icontains=sequence)
                        case "start":
                            squery &= Q(nucleotide_sequence__istartswith=sequence)
                        case "end":
                            squery &= Q(nucleotide_sequence__iendswith=sequence)
                        case "exact":
                            squery &= Q(nucleotide_sequence__iexact=sequence)

                    genome_ids = Gene.objects.filter(squery).values_list("chrom__genome__id", flat=True)

                elif is_protein:  # Protein sequence
                    
                    match search_type:
                        case "motif":
                            squery &= Q(protein_sequence__icontains=sequence)
                        case "start":
                            squery &= Q(protein_sequence__istartswith=sequence)
                        case "end":
                            squery &= Q(protein_sequence__iendswith=sequence)
                        case "exact":
                            squery &= Q(protein_sequence__iexact=sequence)


                    genome_ids = Protein.objects.filter(squery).values_list("chrom__genome__id", flat=True)
                
                query &= Q(id__in=genome_ids)

            # Apply additional filters
            if species:
                query &= Q(species__icontains=species)
            if chromosome_id:
                query &= Q(chromosome__id__icontains=chromosome_id)
            if gene_id:
                gene_query = Q(geneSymbol__icontains=gene_id) | Q(gene__icontains=gene_id)

                if chromosome_id:
                    gene_query &= Q(gene_protein__chrom__id=chromosome_id)

                genome_ids = Annotation.objects.filter(gene_query).values_list(
                    "gene_protein__chrom__genome__id", flat=True
                )

                if genome_ids.exists():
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
            gene_query = Q()
            protein_query = Q()
            annotation_query = Q()
            gene_results = []
            protein_results = []

            # if sequence is provided
            if sequence:
                search_type = search_method(sequence)

                sequence = sequence.replace("%", "")  # remove % if it is provided
                # Identify if it's DNA or protein
                is_dna = bool(re.match(r"^[ATGCN]+$", sequence))
                is_protein = bool(re.match(r"^[ACDEFGHIKLMNPQRSTVWY]+$", sequence))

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
            #Build the search query by applying all conditions using AND.
            annotation_query = Q()
            if species:
                annotation_query &= Q(linked_genes__chrom__genome__species__icontains=species)

            #  adding condition if gene is provided 
            if gene_id:
                annotation_query &= (Q(geneSymbol__icontains=gene_id) | Q(gene__icontains=gene_id))

            # adding condition if transcript is provided
            if transcript:
                annotation_query &= Q(gene_protein__id__icontains=transcript)

            # adding condition if chromosome is providede
            if chromosome_id:
                annotation_query &= Q(gene_protein__chrom__id=chromosome_id)
            
            if description:
                annotation_query &= Q(description__icontains=description)

            # query execution and filtering
            relevant_gene_ids = Annotation.objects.filter(
                annotation_query
            ).values_list("gene_protein__id", flat=True).distinct()

            
            if relevant_gene_ids.exists():
                gene_query &= Q(id__in=relevant_gene_ids)
                protein_query &= Q(id__in=relevant_gene_ids)
            

            # Final filtering of genes and proteins
            gene_results = list(Gene.objects.filter(gene_query & Q(id__in=relevant_gene_ids)).distinct())
            protein_results = list(Protein.objects.filter(protein_query& Q(id__in=relevant_gene_ids)).distinct())
            #  Collecting unique IDs
            unique_ids = set(g.id for g in gene_results) & set(p.id for p in protein_results)

            #  Final results
            results = [{"id": unique_id, "type": "Gene/Protein"} for unique_id in unique_ids]
            # Final verification: if we don't have results, we get an error message
        if results:
            request.session['results_ids'] = [result['id'] for result in results]
            return render(request, "annot/search_results.html", {"results": results})
        else:
            if request.GET:
                error_message = "No results found. Try refining your search criteria."
            else:
                error_message=None
    return render(
                    request,
                    "annot/genome_search.html",
                    {"form": form, "error_message": error_message},
                )

def download_results(request):
    if request.method =="POST":
        # Retrieve results
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError as e:
            return JsonResponse({"success": False, "message": "Invalid JSON."}, status=400)
    
        results_ids = data.get('results_ids', [])

        # Retrieve the filters chosen by user
        selected_fields = data.get('fields',[])
        if not results_ids:
            return JsonResponse({"success": False, "message": "No results to download."}, status=400)

        # create an HTTP response with a text file to be downloaded 
        response = HttpResponse(content_type='text/plain')
        response['Content-Disposition'] = 'attachment; filename="results_export.txt"'

        #  create a csv file to write the file with ; 
        writer = csv.writer(response, delimiter=';')

        # Header Creation
        header = []
        if 'genome_id' in selected_fields:
            header.append("Genome ID")
        if 'species' in selected_fields:
            header.append("Species")
        if 'chromosome' in selected_fields:
            header.append("Chromosome")
        if 'id' in selected_fields:
            header.append("ID")
        if 'strand' in selected_fields:
            header.append("Strand")
        if 'position_DNA' in selected_fields:
            header.append("Start")
            header.append("End")
        if 'sequence_DNA' in selected_fields:
            header.append("Sequence DNA")
        if 'position_gene' in selected_fields:
            header.append("Start")
            header.append("End")
        if 'gene_type' in selected_fields:
            header.append("Type")
        if 'gene' in selected_fields:
            header.append("Gene")
        if 'gene_symbol' in selected_fields:
            header.append("Gene Symbol")
        if 'sequence_protein' in selected_fields:
            header.append("Sequence Protein")
        if 'position_protein' in selected_fields:
            header.append("Start")
            header.append("End")
        if 't_type' in selected_fields:
            header.append("Transcript type")
        if 'statut' in selected_fields:
            header.append("Statut")
        if 'description' in selected_fields:
            header.append("Description")

        writer.writerow(header)  # write the header

        # writing results in a file
        for result_id in results_ids:
            row = []
            object = GeneProtein.objects.get(id=result_id)
            prot = Protein.objects.get(id=result_id)
            gene = Gene.objects.get(id=result_id)
            annot = object.current_annotation
            if 'id' in selected_fields:
                row.append(result_id)
            if 'genome_id' in selected_fields:
                row.append(object.chrom.genome.id)
            if 'species' in selected_fields:
                row.append(object.chrom.genome.species)
            if 'chromosome' in selected_fields:
                row.append(object.chrom.id)
            if 'strand' in selected_fields:
                row.append(object.strand)
            if 'position_DNA' in selected_fields:
                row.append(gene.start)
                row.append(gene.end)
            if 'sequence_DNA' in selected_fields:
                row.append(gene.nucleotide_sequence)
            if 'position_gene' in selected_fields:
                row.append(gene.start)
                row.append(gene.end)
            if 'gene_type' in selected_fields:
                row.append(annot.geneBiotype)
            if 'gene' in selected_fields:
                row.append(annot.gene)
            if 'gene_symbol' in selected_fields:
                row.append(annot.geneSymbol)
            if 'sequence_protein' in selected_fields:
                row.append(prot.protein_sequence)
            if 'position_protein' in selected_fields:
                row.append(prot.start)
                row.append(prot.end)
            if 't_type' in selected_fields:
                row.append(annot.transcriptBiotype)
            if 'statut' in selected_fields:
                row.append(annot.status)
            if 'description' in selected_fields:
                row.append(annot.description)
            
            writer.writerow(row)
 
        return response
      
