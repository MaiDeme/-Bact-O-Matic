from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import CustomUser, Annotation
import re
from django.core.exceptions import ValidationError
from urllib.parse import unquote

# Sign up Form and security checks 
class SignupForm(UserCreationForm):
    role = forms.ChoiceField(
        choices=CustomUser.ROLE_CHOICES,  
        label="Role",
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    email = forms.EmailField(
        label="Email Address",
        required=True,
        error_messages={'required': 'Please enter your email address!'},
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Enter your email (required)'}),
    )

    first_name = forms.CharField(
        label="First Name",
        required=True,
        error_messages={'required': 'Please enter a name!'},
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter your first name (required)'}),
    )

    last_name = forms.CharField(
        label="Last Name",
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter your last name (optional)'}),
    )

    phone_number = forms.CharField(
        label="Phone Number",
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter your phone number (optional)'}),
    )

    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Create a password'}),
    )

    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Confirm your password'}),
    )

    class Meta:
        model = CustomUser
        fields = ('email', 'first_name', 'last_name', 'phone_number', 'role', 'password1', 'password2')
    def clean_first_name(self):
        """ Ensure first name contains only letters. """
        first_name = self.cleaned_data.get('first_name')
        if not first_name.isalpha():
            raise ValidationError("First name should contain only letters.")
        return first_name

    def clean_last_name(self):
        """ Ensure last name contains only letters if provided. """
        last_name = self.cleaned_data.get('last_name')
        if last_name and not last_name.isalpha():
            raise ValidationError("Last name should contain only letters.")
        return last_name

    def clean_phone_number(self):
        """ Ensure phone number contains only digits if provided. """
        phone_number = self.cleaned_data.get('phone_number')
        if phone_number and not phone_number.isdigit():
            raise ValidationError("Phone number should contain only digits.")
        return phone_number


    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = self.cleaned_data['role']
        if commit:
            user.save()  # Save the user
        return user


# Update Profile Form and security check
class CustomUserUpdateForm(forms.ModelForm):
    email = forms.EmailField(
        label="Email Address",
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'readonly': 'readonly'}),
    )

    first_name = forms.CharField(
        label="First Name",
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter your first name'}),
    )

    last_name = forms.CharField(
        label="Last Name",
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter your last name'}),
    )

    phone_number = forms.CharField(
        label="Phone Number",
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter your phone number'}),
    )

    role = forms.ChoiceField(
        choices=CustomUser.ROLE_CHOICES,  
        label="Role",
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = CustomUser
        fields = ["email", "first_name", "last_name", "phone_number", 'role']
    def clean_first_name(self):
        """ Ensure first name contains only letters. """
        first_name = self.cleaned_data.get('first_name')
        if not first_name.isalpha():
            raise ValidationError("First name should contain only letters.")
        return first_name

    def clean_last_name(self):
        """ Ensure last name contains only letters if provided. """
        last_name = self.cleaned_data.get('last_name')
        if last_name and not last_name.isalpha():
            raise ValidationError("Last name should contain only letters.")
        return last_name

    def clean_phone_number(self):
        """ Ensure phone number contains only digits if provided. """
        phone_number = self.cleaned_data.get('phone_number')
        if phone_number and not phone_number.isdigit():
            raise ValidationError("Phone number should contain only digits.")
        return phone_number
 


# Annotation form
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

   

# Blast Form for searches
class BlastForm(forms.Form):
    PROGRAM_CHOICES = [
        ('blastn', 'BLASTN (DNA vs DNA)'),
        ('blastp', 'BLASTP (Protein vs Protein)'),
    ]

    program = forms.ChoiceField(
        choices=PROGRAM_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
        label="🔍 Select BLAST Program",
        initial='blastn',
        help_text="Choose between BLASTN for nucleotide sequences and BLASTP for protein sequences."
    )

    sequence = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 6,
            'placeholder': 'Enter your DNA or protein sequence here...',
        }),
        label="🧬 Input Sequence",
        max_length=5000,
        help_text="Paste your DNA or protein sequence here (max 5000 characters)."
    )

    def clean_sequence(self):
        """Ensures the sequence contains only valid DNA or protein characters."""
        sequence = self.cleaned_data.get('sequence', '').strip().upper()

        # Regular expressions for validation
        dna_pattern = re.compile(r'^[ATGCN\s]+$', re.IGNORECASE)  # DNA
        protein_pattern = re.compile(r'^[ACDEFGHIKLMNPQRSTVWY\s]+$', re.IGNORECASE)  # Protein

        # Determine validation rule based on program choice
        program = self.cleaned_data.get('program')
        if program == 'blastn' and not dna_pattern.match(sequence):
            raise forms.ValidationError("⚠️ Invalid DNA sequence! Use only A, T, G, C, or N.")
        elif program == 'blastp' and not protein_pattern.match(sequence):
            raise forms.ValidationError("⚠️ Invalid Protein sequence! Use only valid amino acid symbols.")

        return sequence


class BlastUniprotForm(forms.Form):
    gene_name = forms.CharField(
        widget=forms.Textarea(attrs={'placeholder':'Enter your gene name here.'}),
        max_length=5000,
    )

# Class that contains the search form and the cleaning functions to be applied
class GenomeSearchForm(forms.Form):
    output_type = forms.ChoiceField(
        label='🔍 Search in',
        choices=[('genome', 'Genome'), ('gene_protein', 'Gene/Protein')],
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    sequence = forms.CharField(
        label='🧬 Sequence:',
        required=False,  
        widget=forms.Textarea(attrs={
            'class': 'form-control', 
            'placeholder': 'Enter DNA (ATGCN) or protein sequences (ACDEFGHIKLMNPQRSTVWY). Use "%" for motif searches (e.g., ATGC, %ATGC%, ATGC%).',
            'rows': 3
        }),
    )

    species = forms.CharField(
        label='🌍 Species',
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter species name'}),
    )

    chromosome = forms.CharField(
        label='🧬 Chromosome',
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter chromosome ID'}),
    )

    transcript = forms.CharField(
        label='📜 Transcript',
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter transcript ID'}),
    )

    gene = forms.CharField(
        label='🧬 Gene',
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter gene ID or symbol'}),
    )

    description = forms.CharField(
        label='📝 Description',
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control', 
            'placeholder': 'Enter gene/protein function',
            'rows': 2
        }),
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

