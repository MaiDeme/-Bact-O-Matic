from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import CustomUser, Annotation

class SignupForm(UserCreationForm):
    role = forms.ChoiceField(
        choices=CustomUser.ROLE_CHOICES,  # Use choices from the model
        label="Role",
        required=True,
    )

    class Meta:
        model = CustomUser
        fields = ('email', 'first_name', 'last_name', 'phone_number', 'role', 'password1', 'password2')

    def save(self, commit=True):
        # Save the role with the rest of the form data
        user = super().save(commit=False)
        user.role = self.cleaned_data['role']
        if commit:
            user.save()  # Call the save method of CustomUser
        return user

class CustomUserUpdateForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = ["email", "first_name", "last_name", "phone_number", 'role']  


class AnnotationForm(forms.ModelForm):
    class Meta:
        model = Annotation
        fields = ['gene', 'geneSymbol', 'geneBiotype', 'transcriptBiotype', 'description']

class BlastForm(forms.Form):
    sequence = forms.CharField(
        widget=forms.Textarea(attrs={'placeholder': 'Enter your sequence here'}),
        label="DNA Sequence",
        max_length=5000,
        help_text="Paste yout DNA sequence here (max 5000 characters)."
    )
    database = forms.ChoiceField(
        choices=[('core_nt','Core nucleotide database'),
                ('refseq_select', 'RefSeq Select RNA sequences'),
                ('refseq_rna', 'Reference RNA sequences'),
                ('refseq_reference_genomes', 'RefSeq Reference genomes'),
                ('refseq_genomes', 'RefSeq Genome Database'),
                ('nr/nt', 'Nucleotide collection'),
                ('wgs', 'Whole-genome shotgun contigs'),
                ('est', 'Expressed sequence tags'),
                ('sra', 'Sequence Read Archive'),
                ('tsa', 'Transcriptome Shotgun Assembly'),
                ('tls', 'Targeted Loci'),
                ('htgs', 'High throughput genomic sequences'),
                ('pat', 'Patent sequences'),
                ('pdb', 'PDB nucleotide database'),
                ('refseq_gene', 'Human RefSeqGene sequences'),
                ('gss', 'Genomic survey sequences'),
                ('dbsts', 'Sequence tagged sites')
    ],
        label="Database",
        help_text="Select the BLAST database to search against."
    )
