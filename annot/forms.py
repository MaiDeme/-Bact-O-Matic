from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import CustomUser, Annotation
import re
from django.core.exceptions import ValidationError
from urllib.parse import unquote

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
        fields = [
            "gene",
            "geneSymbol",
            "geneBiotype",
            "transcriptBiotype",
            "description",
            "annotation_comment",
        ]
        widgets = {
            "gene": forms.TextInput(attrs={"class": "form-control", "placeholder": "Required"}),
            "geneSymbol": forms.TextInput(attrs={"class": "form-control", "placeholder": "Optional"}),
            "geneBiotype": forms.TextInput(attrs={"class": "form-control", "placeholder": "Required"}),
            "transcriptBiotype": forms.TextInput(attrs={"class": "form-control", "placeholder": "Optional"}),
            "description": forms.Textarea(attrs={"rows": 3, "class": "form-control", "placeholder": "Required"}),
            "annotation_comment": forms.Textarea(
                attrs={"rows": 2, "class": "form-control", "placeholder": "Optional comment from the annotator"}
            ),
        }

   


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


class GenomeSearchForm(forms.Form):
    output_type = forms.ChoiceField(
        label='Search in',
        choices=[('genome', 'Genome'), ('gene_protein', 'Gene/Protein')],
        required=True,
    )
    sequence = forms.CharField(
        label='Sequence:',
        required=False,  
        widget=forms.Textarea(attrs={'placeholder': 'DNA (ATGCN) or protein sequences (ACDEFGHIKLMNPQRSTVWY). For motif searches, use "%" (e.g., ATGC, %ATGC%, or ATGC%)'}),
    )
    species = forms.CharField(
        label='Species',
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={'placeholder': 'Enter species name'}),
    )
    chromosome = forms.CharField(
        label='Chromosome',
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={'placeholder': 'Enter chromosome ID'}),
    )
    transcript = forms.CharField(
        label='Transcript',
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={'placeholder': 'Enter transcript ID'}),
    )
    gene = forms.CharField(
        label='Gene',
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={'placeholder': 'Enter gene ID or symbol'}),
    )
    description = forms.CharField(
        label='Description',
        required=False,
        widget=forms.Textarea(attrs={'placeholder': 'Enter gene/protein function'}),
    )

    def clean_sequence(self):
        """
        Validates the sequence field to ensure it adheres to the expected format for DNA or protein sequences.
        """
        sequence = self.cleaned_data.get('sequence', '')
        output_type = self.cleaned_data.get('output_type')

        if sequence:
            print("Recognizing input as a sequence")
            sequence = ''.join(sequence.split())  
            sequence = unquote(sequence)  
            print(sequence)

            # Validate genome search sequence format
            if output_type == 'genome' and not re.fullmatch(r'^%?[ACDEFGHIKLMNPQRSTVWY]*%?$', sequence):
                raise ValidationError("Error: Please make sure you enter a valid sequence.", code='invalid')

            # Check sequence length
            if len(sequence) < 3:
                raise ValidationError("Sequence is too short. Minimum length is 3 characters.", code='invalid')
            if len(sequence) > 924:
                raise ValidationError("Sequence is too long. Maximum length is 924 characters.", code='invalid')

            # Ensure sequence matches DNA or protein format
            if not re.fullmatch(r'^%?[ATGCN]*%?$', sequence) and not re.fullmatch(r'^%?[ACDEFGHIKLMNPQRSTVWY]*%?$', sequence):
                raise ValidationError("Sequence must be a valid DNA (ATGCN) or protein sequence (ACDEFGHIKLMNPQRSTVWY).", code='invalid')

        return sequence

    def validate_alphanumeric(self, field_value, field_name):
        """
        General validation function to check if a field contains only letters and numbers.
        """
        if field_value and not re.fullmatch(r'^[a-zA-Z0-9 ]+$', field_value): 
            raise ValidationError(f"{field_name} must contain only letters or/and numbers. No special characters allowed.")

        return field_value

    def clean_species(self):
        """ Validate species (letters & numbers only) """
        return self.validate_alphanumeric(self.cleaned_data.get('species', ''), "Species")

    def clean_chromosome(self):
        """ Validate chromosome (letters & numbers only) """
        return self.validate_alphanumeric(self.cleaned_data.get('chromosome', ''), "Chromosome")

    def clean_transcript(self):
        """ Validate transcript (letters & numbers only) """
        return self.validate_alphanumeric(self.cleaned_data.get('transcript', ''), "Transcript")

    def clean_gene(self):
        """ Validate gene (letters & numbers only) """
        return self.validate_alphanumeric(self.cleaned_data.get('gene', ''), "Gene")

    def clean_description(self):
        """ Validate description (letters & numbers only) """
        return self.validate_alphanumeric(self.cleaned_data.get('description', ''), "Description")

    def clean(self):
        """
        Ensures at least one search criterion is provided and combines criteria with an AND condition.
        """
        cleaned_data = super().clean()
        sequence = cleaned_data.get('sequence')
        species = cleaned_data.get('species')
        chromosome = cleaned_data.get('chromosome')
        gene = cleaned_data.get('gene')
        transcript = cleaned_data.get('transcript')
        description = cleaned_data.get('description')

        # Require at least one search criterion
        if not any([sequence, species, chromosome, gene, transcript, description]):
            raise ValidationError(
                "You must provide at least one search criterion (sequence, species, chromosome, gene, transcript, or description).",
                code='invalid',
            )

        return cleaned_data

