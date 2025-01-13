from django.shortcuts import render, redirect
from django.views.generic import CreateView
from django.urls import reverse_lazy
from django.contrib.auth import login, logout  
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm   

from .forms import SignupForm
from .models import AnnotationGenome


def example_view(request):
    context = {
        'greeting': 'Welcome!',
    }
    return render(request, 'annot/example.html', context)


def signup_view(request):
    if request.method == 'POST':
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save() 
            login(request, user)
            return redirect('/annot/')
    else:
        form = SignupForm()
    return render(request, 'registration/signup.html', {'form': form})

@login_required
def annotations_list_view(request):
    annotations = AnnotationGenome.get_visible_annotations(request.user)
    return render(request, "annot/annotation_list.html", {"annotations": annotations})



def home_view(request):
    return render(request, 'home.html')