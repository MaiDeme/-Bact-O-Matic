from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import CustomUser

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
        return userfrom django import forms 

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