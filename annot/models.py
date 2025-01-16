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
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="lecteur")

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
    # Field to store the genomic sequence as text
    sequence = models.TextField(
        null=True,  # can be empty in the database
        blank=True,  # can be left empty in forms
        help_text="Complete nucleotide sequence of the genome",
    )

    # to store the chromosome name or identifier:
    chromosome = models.CharField(
        max_length=255, help_text="Name or identifier of the chromosome"
    )

    # to store the start and end  position of the sequence on the chromosome
    start = models.IntegerField(
        null=True, help_text="Start position of the sequence on the chromosome."
    )
    end = models.IntegerField(
        null=True, help_text="End position of the sequence on the chromosome."
    )
    strand = models.IntegerField(
        null=True,
        help_text="Strand direction: 1 for forward, -1 for reverse, 0 for unknown.",
    )

    # verifying conditions ...
    def clean(self):
        if self.start and self.end and self.start > self.end:
            raise ValidationError("Start position cannot be greater than end position.")

    # storing the upload or modification time
    upload_time = models.DateTimeField(
        auto_now_add=True,  # Automatically updates to the current time when object is saved
        help_text="Timestamp when the genome was uploaded.",
    )

    # Boolean field to indicate whether the sequence has been validated
    is_validated = models.BooleanField(
        "validated",
        default=False,
        help_text="Indicates whether this genome sequence has been validated.",
    )

    # String representation of the object
    def __str__(self):
        return self.chromosome

    # this part can be modified or removed if u want
    class Meta:
        verbose_name_plural = "Genomes"


#######################################################################################################
# Class that focuses on individual genes or proteins, their sequences, and their positions on a genome
########################################################################################################
class AbstractGeneProtein(models.Model):
    accession_number = models.CharField(
        max_length=255, help_text="Unique identifier for the gene or protein"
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
        "Genome",  # References the Genome model
        on_delete=models.CASCADE,  # Deletes the gene/protein if the associated genome is deleted
    )

    upload_time = models.DateTimeField(auto_now_add=True)

    # Boolean field to indicate whether this gene/protein has been validated
    is_validated = models.BooleanField("validated", default=False)

    # String representation of the object
    def __str__(self):
        # Combines the accession number and the type for a meaningful representation
        return self.accession_number + " " + self.type

    class Meta:
        verbose_name = "Gene/Protein"
        verbose_name_plural = "Genes/Proteins"
        abstract = True


class ConcreteModel(AbstractGeneProtein):
    pass


class Gene(ConcreteModel):
    TYPE = "Gene"


class Protein(ConcreteModel):
    TYPE = "Protein"


####################################################################
# Class that represents an annotation with the related information
####################################################################
class Annotation(models.Model):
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

    # Fields specific to Annotation
    species = models.CharField(max_length=255, default="unknown")
    annotation_time = models.DateTimeField(null=True, blank=True)
    validation_time = models.DateTimeField(auto_now=True)

    gene_protein = models.ForeignKey(ConcreteModel, on_delete=models.CASCADE)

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
    status = models.CharField(
        max_length=50,
        choices=ROLE_CHOICES,
        default=PENDING,
        help_text="Current status of the annotation",
    )
    comment = models.TextField(
        blank=True, help_text="Optional comment or feedback on the annotation"
    )

    # Validation flags
    is_annotated = models.BooleanField(default=False)
    is_validated = models.BooleanField(default=False)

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
            return Annotation.objects.all()
        elif user.groups.filter(name="Annotator").exists():
            return Annotation.objects.filter(Q(is_validated=True) | Q(annotator=user))
        else:
            return Annotation.objects.filter(is_validated=True)

    class Meta:
        verbose_name = "Annotation"
        verbose_name_plural = "Annotations"
        permissions = [
            ("validate_annotation", "Can validate annotations"),
        ]
