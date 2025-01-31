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
            raise ValueError(("The Email must be set"))
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self.db)
        return user

    def create_superuser(self, email, password, **extra_fields):
        """
        Create and save a SuperUser with the given email and password.
        """
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError(("Superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(("Superuser must have is_superuser=True."))
        return self.create_user(email, password, **extra_fields)


class CustomUser(AbstractUser):
    username = None
    email = models.EmailField(("email address"), unique=True)
    first_name = models.CharField(blank=True, max_length=150, verbose_name="first name")
    last_name = models.CharField(blank=True, max_length=150, verbose_name="last name")
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    last_login_time = models.DateTimeField(auto_now=True)

    ROLE_CHOICES = [
        ("reader", "Reader"),
        ("annotator", "Annotator"),
        ("validator", "Validator"),
    ]
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="reader")

    USERNAME_FIELD = "email"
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


##################################
# Class that represents the genome
##################################
class Genome(models.Model):

    class State(models.IntegerChoices):
        BLANK = (0, "No genes/proteins")
        IN_WORK = (1, "In work")
        VALIDATED = (2, "Validated")

    id = models.CharField(max_length=255, primary_key=True)
    species = models.CharField(max_length=255)
    strain = models.CharField(max_length=255)
    substrain = models.CharField(max_length=255, blank=True)

    status = models.IntegerField(choices=State.choices, default=State.BLANK)
        
    def __str__(self):
        return self.species + " " + self.strain

###########################
# Class for the chromosome
###########################
class Chromosome(models.Model):
    class State(models.IntegerChoices):
        BLANK = (0, "Not annotated")
        IN_WORK = (1, "In work")
        VALIDATED = (2, "Validated")

    class Strand(models.IntegerChoices):
        FORWARD = (1, "Forward")
        REVERSE = (-1, "Reverse")

    id = models.CharField(max_length=255,primary_key=True)
    sequence = models.CharField(max_length = int(1e8))
    start = models.IntegerField(default=1)
    end = models.IntegerField()
    strand = models.IntegerField(choices=Strand.choices, default=Strand.FORWARD)

    genome = models.ForeignKey(Genome, on_delete=models.CASCADE)

    # verifying conditions ...
    def clean(self):
        if self.start and self.end and self.start > self.end:
            raise ValidationError("Start position cannot be greater than end position.")

    # storing the upload or modification time
    upload_time = models.DateTimeField(
        auto_now_add=True,  # Automatically updates to the current time when object is saved
        help_text="Timestamp when the genome was uploaded.",
    )

    # String representation of the object
    def __str__(self):
        return self.id


#######################################################################################################
# Class that focuses on individual genes or proteins, their sequences, and their positions on a genome
########################################################################################################
class GeneProtein(models.Model):
    class Strand(models.IntegerChoices):
        FORWARD = (1, "Forward")
        REVERSE = (-1, "Reverse")
    
    id = models.CharField(max_length = 255, primary_key=True)
    
    start = models.IntegerField()
    end = models.IntegerField()
   
    chrom = models.ForeignKey(Chromosome, on_delete=models.CASCADE)

    TYPE = "Gene/Protein"

    # verification step
    def clean(self):
        if self.start > self.end:
            raise ValidationError("Start position cannot be greater than end position.")

    # String representation of the object
    def __str__(self):
        # Combines the accession number and the type for a meaningful representation
        return self.id + " " + self.TYPE

    class Meta:
        verbose_name = "Gene/Protein"
        verbose_name_plural = "Genes/Proteins"

class Gene(GeneProtein):
    TYPE = "Gene"

    # Sequence for the gene (nucleotide sequence)
    nucleotide_sequence = models.TextField(help_text="The nucleotide sequence of the gene.",default="ATGC")

    def __str__(self):
        return f"Gene {self.id}"


class Protein(GeneProtein):
    TYPE = "Protein"

    # Sequence for the protein (amino acid sequence)
    protein_sequence = models.TextField(help_text="The amino acid sequence of the protein.",default="KLMK")

    def __str__(self):
        return f"Protein {self.id}"

####################################################################
# Class that represents an annotation with the related information
####################################################################
class Annotation(models.Model):
    class State(models.IntegerChoices):
        NOT_ANNOTATED = (0, "Not annotated")
        IN_WORK = (1, "In work")
        PENDING = (2, "Pending")
        VALIDATED = (3, "Validated")
        REJECTED = (4, "Rejected")
    

    # Fields specific to Annotation
    annotation_time = models.DateTimeField(null=True, blank=True)
    validation_time = models.DateTimeField(auto_now=True,null=True)

    gene = models.CharField(max_length=255)
    geneSymbol = models.CharField(max_length=255, blank = True)
    geneBiotype = models.CharField(max_length=255, blank = True)
    transcriptBiotype = models.CharField(max_length=255, blank = True)
    description = models.TextField(blank = True)

    gene_protein = models.ForeignKey(
        "GeneProtein",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        help_text="Gene or protein to annotate",
    )

    # Metadata for the annotation
    annotator = models.ForeignKey(
        "CustomUser",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        help_text="User who created this annotation",
    )
    validator = models.ForeignKey(
        "CustomUser",
        related_name="validated_annotations",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="User who validated this annotation",
    )
    status = models.IntegerField(choices=State.choices, default=State.NOT_ANNOTATED)

    comment = models.TextField(
        blank=True, help_text="Optional comment or feedback on the annotation"
    )

    # String representation
    def __str__(self):
        if self.gene_protein:
            return f"Annotation for {self.gene_protein.accession_number} - Status: {self.status}"
        return f"Annotation - Status: {self.status}"
    
    @staticmethod
    def get_visible_annotations(user):
        """
        Static method to return visible annotations for a given user.
        """
        if user.groups.filter(name="Validator").exists():
            # Validators can see all annotations
            return Annotation.objects.all()
        elif user.groups.filter(name="Annotator").exists():
            # Annotators can see validated annotations or their own annotations
            return Annotation.objects.filter(Q(status=Annotation.State.VALIDATED) | Q(annotator=user))
        else:
            # Other users can only see validated annotations
            return Annotation.objects.filter(status=Annotation.State.VALIDATED)

    class Meta:
        verbose_name = "Annotation"
        verbose_name_plural = "Annotations"
        permissions = [
            ("validate_annotation", "Can validate annotations"),
        ]


####################################################################
# Class that saves blast tasks and their status
####################################################################

class BlastTask(models.Model):
    STATUS_CHOICES = [
        ('PENDING','Pending'),
        ('RUNNING','Running'),
        ('SUCCES', 'Succes'),
        ('FAILED','Failed'),
    ]
    id = models.AutoField(primary_key=True)
    sequence = models.TextField()
    database = models.CharField(max_length=50)
    status = models.CharField(max_length=10,choices=STATUS_CHOICES,default='PENDING')
    result = models.TextField(null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

