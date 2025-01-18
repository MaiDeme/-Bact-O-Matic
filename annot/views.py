from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import CreateView, DetailView
from django.urls import reverse_lazy
from django.contrib.auth import login, logout  
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm  
from django.http import JsonResponse
from .forms import BlastForm 
import requests
import time

from django.core.paginator import Paginator

from .forms import SignupForm
from .models import Annotation, GeneProtein


def home_view(request):
    return render(request, 'annot/home.html')


def signup_view(request):
    if request.method == 'POST':
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save() 
            login(request, user)
            return redirect('annot/home.html')
    else:
        form = SignupForm()
    return render(request, 'registration/signup.html', {'form': form})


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