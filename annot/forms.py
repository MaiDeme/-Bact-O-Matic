from django import forms 

class BlastForm(forms.Form):
    sequence = forms.CharField(
        widget=forms.Textarea(attrs={'placeholder': 'Enter your sequence here'}),
        label="DNA Sequence",
        max_length=5000,
        help_text="Paste yout DNA sequence here (max 5000 characters)."
    )
    # database = forms.ChoiceField(
    #     choices=[('nt','Nucleotide'),('nr','Protein')],
    #     label="Database",
    #     help_text="Select the BLAST database to search against."
    # )