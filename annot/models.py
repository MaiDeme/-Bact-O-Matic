from django.db import models
from django.db.models import Q
from django.contrib.auth.models import AbstractUser, Group
from django.contrib.auth.base_user import BaseUserManager
    

class CustomUserManager(BaseUserManager):
    """
    Custom user model manager where email is the unique identifiers
    for authentication instead of usernames.
    """
    def create_user(self, email, password, **extra_fields):
        """
        Create and save a User with the given email and password.
        """
        if not email:
            raise ValueError(('The Email must be set'))
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self.db)
        return user

    def create_superuser(self, email, password, **extra_fields):
        """
        Create and save a SuperUser with the given email and password.
        """
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError(('Superuser must have is_staff=True.'))
        if extra_fields.get('is_superuser') is not True:
            raise ValueError(('Superuser must have is_superuser=True.'))
        return self.create_user(email, password, **extra_fields)

class CustomUser(AbstractUser):
    username = None
    email = models.EmailField(('email address'), unique=True)
    first_name = models.CharField(blank=True, max_length=150, verbose_name='first name')
    last_name = models.CharField(blank=True, max_length=150, verbose_name='last name')
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    last_login_time = models.DateTimeField(auto_now=True)

    ROLE_CHOICES = [
        ('reader', 'Reader'),
        ('annotator', 'Annotator'),
        ('validator', 'Validator'),
    ]
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='lecteur')

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    def save(self, *args, **kwargs):
            # Ensure the role is set
        if self.role:
            # Call the original save method
            super().save(*args, **kwargs)

            # Get or create the corresponding group
            group, _ = Group.objects.get_or_create(name=self.role.capitalize())

            # Add the user to the group
            self.groups.add(group)
        else:
            raise ValueError("User must have a role set before saving.")

    def __str__(self):
        return self.email

#####################################################
# Class that represents the annotation (dummy class to avoid errors)
# ###################################################  
# TO MODIFY  
class AnnotationGenome(models.Model):
    annotation_text = models.CharField(max_length=255)

    annotator = models.ForeignKey(
        'CustomUser',  
        on_delete=models.CASCADE, 
        null=True,  
        blank=True 
    )

    is_validated = models.BooleanField('validated',  
        default=False)

    class Meta:
        permissions = [
            (
                "validate_annotationgenome",
                "Can validate annotation"
            )
        ]
    
    def __str__(self):
        return self.annotation_text

    @staticmethod
    def get_visible_annotations(user):
        """
        Static method to return visible annotations for a given user.
        """
        if user.groups.filter(name="Validator").exists():
            return AnnotationGenome.objects.all()
        elif user.groups.filter(name="Annotator").exists():
            return AnnotationGenome.objects.filter(Q(is_validated=True) | Q(annotator=user))
        else:
            return AnnotationGenome.objects.filter(is_validated=True)

