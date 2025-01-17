from django.shortcuts import render
from django.http import JsonResponse
from .forms import BlastForm 
import requests
import time

BLAST_URL = "https://blast.ncbi.nlm.nih.gov/Blast.cgi"


# Create your views here.
def blast_search(request):
    if request.method == 'POST' : 
        form = BlastForm(request.POST)
        if form.is_valid():
            sequence = form.cleaned_data['sequence']
            #database = form.clean_data['database']
            
            # Soumission de la séquence 
            params = {
                "CMD": "Put",
                "PROGRAM": "blastn",
                "DATABASE": "nt",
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
    params = {"CMD": "Get", "RID": rid, "FORMAT_TYPE": "JSON"}
    response = requests.get(BLAST_URL, params=params)
    return response.json()