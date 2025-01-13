from django.db import models
from django.db.models import Q
from django.contrib.auth.models import AbstractUser, Group
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from jsonschema import ValidationError

    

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


###############################################
# Class that represents the annotations status
################################################
class AnnotationStatus(models.Model):
    # Define the possible statuses for annotations here we have 3 possible statuses
    VALIDATED = "validated"
    PENDING = "pending"
    REFUSED = "refused"

    # List of choices available for the `status` field
    ROLE_CHOICES = [
        (VALIDATED, "validated"),
        (PENDING, "pending"),
        (REFUSED, "refused"),
    ]

    # Reference to the type of content this annotation is associated with
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)

    # Unique identifier for the object being annotated (linked to `content_type`)
    object_id = models.PositiveIntegerField()

    # Reference to the validator
    validator = models.ForeignKey("CustomUser", on_delete=models.CASCADE)

    content_object = GenericForeignKey("content_type", "object_id")

    comment = models.TextField(
        blank=True
    )  # This field can be left blank if the user does not insert a comment for the annotation

    # Field to store the annotation's status (validated, pending, refused) as defined above
    status = models.CharField("status", choices=ROLE_CHOICES, max_length=50)

    # Field to store the date and time of the last modification
    validation_time = models.DateTimeField(auto_now=True)

    # String representation of the model
    def __str__(self):
        return (
            str(self.object_id) + ": " + self.status
        )  # Example output: "5: validated"

    # Metadata for the model
    class Meta:
        verbose_name_plural = "Annotation statuses"


##################################
# Class that represents the genome
##################################
class Genome(models.Model):
    # Field to store the genomic sequence as text (e.g., "ATCG...")
    sequence = models.TextField(
        null=True,  # can be empty in the database
        blank=True,  # can be left empty in formss
    )

    # to store the chromosome name or identifier:
    chromosome = models.CharField(max_length=255)

    # to store the start and end  position of the sequence on the chromosome
    start = models.IntegerField(null=True)
    end = models.IntegerField(null=True)
    strand = models.IntegerField(null=True)
    
    #verifying conditions ...
    def clean(self):
        if self.start and self.end and self.start > self.end:
            raise ValidationError("Start position cannot be greater than end position.")


    # storing the upload or modification time
    upload_time = models.DateTimeField(
        auto_now_add=True  # Automatically updates to the current time when the object is saved
    )

    # Boolean field to indicate whether the sequence has been validated
    is_validated = models.BooleanField("validated", default=False)

    # String representation of the object
    def __str__(self):
        return self.chromosome

    # this part can be modified or removed if u want
    class Meta:
        verbose_name_plural = "Genomes"

#####################################################################################
# Class that represents the annotation of a genome and adds supplementary information
######################################################################################
class AnnotationGenome(models.Model):

    # Field to store the species associated with the genome
    species = models.CharField(
        max_length=255,  
        default='unknown'  
    )

    annotation_time = models.DateTimeField(
        null=True 
    )

    # ForeignKey linking to the Profile model, representing the person who annotated the genome
    annotator = models.ForeignKey(
        'CustomUser',  
        on_delete=models.CASCADE,  # If the annotator is deleted, the annotation is also deleted
        null=True,  
        blank=True 
    )
    # One-to-One relationship linking this annotation to a specific Genome instance
    genome = models.OneToOneField(
        'Genome', 
        on_delete=models.CASCADE 
    )

    # Boolean field to indicate whether the genome has been annotated
    is_annotated = models.BooleanField(
        'annotated',  
        default=False  
    )

    is_validated = models.BooleanField('validated',  
        default=False)

    # Generic relation to allow this model to include comments using the AnnotationStatus model
    comments = GenericRelation(
        'AnnotationStatus'  # Annotation status model has been defined above
    )

    def __str__(self):
        return self.species
    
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
        
    class Meta:
        verbose_name = "Annotation Genome"  
        verbose_name_plural = "Annotation Genomes" 
        permissions = [
            (
                "validate_annotationgenome",
                "Can validate annotation"
            )
        ] 

#######################################################################################################
# Class that focuses on individual genes or proteins, their sequences, and their positions on a genome
########################################################################################################
class GeneProtein(models.Model):
    accession_number = models.CharField(
        max_length=255,
        help_text="Unique identifier for the gene or protein"
    )
    sequence = models.TextField(
        help_text="The biological sequence of the gene or protein"
    )
    start = models.IntegerField(
        help_text="Start position of the gene/protein on the genome."
    )
    end = models.IntegerField(
        help_text="End position of the gene/protein on the genome."
    )

    # verification step
    def clean(self):
        if self.start > self.end:
            raise ValidationError("Start position cannot be greater than end position.")
    
    # ForeignKey linking this gene/protein to a specific Genome instance
    genome = models.ForeignKey(
        'Genome',  # References the Genome model
        on_delete=models.CASCADE  # Deletes the gene/protein if the associated genome is deleted
    )

    upload_time = models.DateTimeField(
        auto_now_add=True  
    )

    # Boolean field to indicate whether this gene/protein has been validated
    is_validated = models.BooleanField(
        'validated', 
        default=False  
    )

    # String representation of the object
    def __str__(self):
        # Combines the accession number and the type for a meaningful representation
        return self.accession_number + " " + self.type

    class Meta:
        verbose_name = "Gene/Protein" 
        verbose_name_plural = "Genes/Proteins"  
        abstract = True

class Gene(GeneProtein):
    TYPE = "Gene"

class Protein(GeneProtein):
    TYPE = "Protein"

