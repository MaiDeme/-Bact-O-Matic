from django.db import models
from django.db.models import Q
from django.db.models.signals import post_save, post_delete
from django.contrib.auth.models import AbstractUser, Group
from django.contrib.auth.base_user import BaseUserManager
from django.dispatch import receiver
from django.utils.timezone import now
from jsonschema import ValidationError
from .constants import AnnotationState

from django.core.mail import send_mail

import random

##################################
# Classes for the User
##################################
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

# Custom user model, with email as identifier and roles
class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ("reader", "Reader"),
        ("annotator", "Annotator"),
        ("validator", "Validator"),
    ]

    username = None
    email = models.EmailField(("email address"), unique=True)
    first_name = models.CharField(blank=True, max_length=150, verbose_name="first name")
    last_name = models.CharField(blank=True, max_length=150, verbose_name="last name")
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    last_login_time = models.DateTimeField(auto_now=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="reader")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = [first_name]

    objects = CustomUserManager()

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        # Ensure the role is set
        if self.role:
            super().save(*args, **kwargs)  # Save first to ensure ID exists

            # Remove user from all existing groups before assigning a new one
            self.groups.clear()

            # Assign the correct group based on the role
            group, _ = Group.objects.get_or_create(name=self.role.capitalize())
            self.groups.add(group)

            # Reset and assign correct permissions
            self.user_permissions.clear()
            self.user_permissions.set(group.permissions.all())

            self.refresh_from_db()  # Reload user to apply changes

            if is_new : # for new user
                # Assign annotations if user is annotator or validator
                if self.role == "annotator" or self.role == "validator":
                    self.assign_annotation()
                send_mail(
                    "BACT-O-MATIC: New user registration",
                    f"Hello {self.first_name},\n\nYour account has been created successfully.\n\nBest regards,\nBACT-O-MATIC",
                    "bact.o.matic@gmail.com",
                    [self.email],
                    fail_silently=False)
        
        else:
            raise ValueError("User must have a role set before saving.")
        super().save(*args, **kwargs)  # Save again to save changes
       

    
    max_sequences = 50
    def get_number_of_annotation(self): # Number of annotations in progress (to assess if user can request more sequences or no
        if self.role in ["annotator", "validator"]:
            return Annotation.objects.filter(annotator=self,status__in=[AnnotationState.IN_WORK,AnnotationState.PENDING,AnnotationState.NOT_ANNOTATED]).count()
        return 0

    def assign_annotation(self):
        if self.role in ["annotator", "validator"]:
            annotations_assigned = self.get_number_of_annotation()
            remaining_annotations = self.max_sequences - annotations_assigned

            if remaining_annotations > 0:
                annotations = list(Annotation.objects.filter(status = AnnotationState.EMPTY)[:500])
                random.shuffle(annotations)  
                annotation_to_assign = annotations[:remaining_annotations]

                for annotation in annotation_to_assign:
                    annotation.annotator = self
                    annotation.status = AnnotationState.NOT_ANNOTATED
                    annotation.save()
                send_mail(
                    "BACT-O-MATIC: New annotations assigned",
                    f"Hello {self.first_name},\n\nYou have been assigned {remaining_annotations} new sequences to annotate.\n\nBest regards,\nBACT-O-MATIC",
                    "bact.o.matic@gmail.com",
                    [self.email],
                    fail_silently=False,
                )
                Annotation.objects.bulk_update(annotation_to_assign, ["annotator", "status"])
                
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
    serotype = models.CharField(max_length=255, blank=True)
    strain = models.CharField(max_length=255,blank=True)
    substrain = models.CharField(max_length=255, blank=True)

    status = models.IntegerField(choices=State.choices, default=State.BLANK)

    def __str__(self):
        return self.species + " "+self.serotype+" " + self.strain + " " + self.substrain


###########################
# Class for the chromosome
###########################
class Chromosome(models.Model):

    class Strand(models.IntegerChoices):
        FORWARD = (1, "Forward")
        REVERSE = (-1, "Reverse")
        UNKNOWN = (0, "Unknown")

    id = models.CharField(max_length=255, primary_key=True)
    sequence = models.CharField(max_length=int(1e8))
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
class GeneProteinQuerySet(models.QuerySet):
    def filter_by_genome(self, genome=None):
        return self.filter(chrom__genome=genome) if genome is not None else self

    def filter_by_annotation(self, status=None):
        if status is None:
            return self  
        if status == "all":
            return self.exclude(current_status__isnull=True)
        return self.filter(current_status__in=status) if isinstance(status, (list, tuple, set)) else self.filter(current_status=status)

    def filter_with_no_annotation(self):
        """Returns only genes without any annotation (current_status=NULL)."""
        return self.filter(current_status__isnull=True)


class GeneProteinManager(models.Manager):
    def get_queryset(self):
        return GeneProteinQuerySet(self.model, using=self._db)

    def filter_by_genome_and_annotation(self, genome=None, status=None):
        """
        Filters genes linked to a given genome (if specified) 
        and having an annotation (optionally filtered by status).
        considering only the most recent annotation via current_status.
        """
        return self.get_queryset().filter_by_genome(genome).filter_by_annotation(status)

    def filter_by_genome_without_annotation(self, genome=None):
        """
        Filters genes linked to a given genome (if specified) 
        that have no annotation.
        """
        return self.get_queryset().filter_by_genome(genome).filter_with_no_annotation()


class GeneProtein(models.Model):

    class Strand(models.IntegerChoices):
        FORWARD = (1, "Forward")
        REVERSE = (-1, "Reverse")
        UNKNOWN = (0, "Unknown")

    id = models.CharField(max_length=255, primary_key=True)

    chrom = models.ForeignKey(Chromosome, on_delete=models.CASCADE)
    strand = models.IntegerField(choices=Strand.choices)
    TYPE = "Gene/Protein"

    
    #current annotation = latest annotation
    current_annotation = models.ForeignKey(
        "Annotation",  
        on_delete=models.SET_NULL, 
        null=True,
        blank=True,
        related_name="linked_genes", 
    )

    # Current status based on the current annotation
    current_status = models.IntegerField(
        choices=AnnotationState.choices,
        null=True,
        blank=True,
        help_text="Status based on the most recent annotation",
    )


    #manager to use filters
    objects = GeneProteinManager()
    
    def update_current_annotation(self):
        """
        update current annotation and current status associated
        """
        latest_annotation = self.annotation_set.order_by('-created_at').first()
        self.current_status = latest_annotation.status if latest_annotation else None
        self.current_annotation = latest_annotation
        self.save()

    # verification step
    def clean(self):
        if self.start > self.end:
            raise ValidationError("Start position cannot be greater than end position.")


    @staticmethod
    def get_gene_counts_by_status(genome):
        """
        Returns gene counts for annotation status category.
        """
        return {
            "validated": Gene.objects.filter_by_genome_and_annotation(genome, [3]).count(),
            "in_progress": Gene.objects.filter_by_genome_and_annotation(genome, [1, 2]).count(),
            "no_annotation": Gene.objects.filter_by_genome_and_annotation(genome, [0, 4, 5, 6]).count() + Gene.objects.filter_by_genome_without_annotation(genome).count(),
        }
    
    @staticmethod
    def get_user_geneproteins(user):
        """
        Retourne un dictionnaire des GeneProtein liés à un utilisateur 
        en fonction du statut de leur dernière annotation.
        """

        geneproteins = {
            "assigned": GeneProtein.objects.filter_by_genome_and_annotation(status=[0])
                .filter(current_annotation__annotator=user),
            "in_progress": GeneProtein.objects.filter_by_genome_and_annotation(status=[1])
                .filter(current_annotation__annotator=user),
            "pending": GeneProtein.objects.filter_by_genome_and_annotation(status=[2])
                .filter(current_annotation__annotator=user),
            "validated": GeneProtein.objects.filter_by_genome_and_annotation(status=[3])
                .filter(current_annotation__annotator=user),
            "rejected": GeneProtein.objects.filter_by_genome_and_annotation(status=[4])
                .filter(current_annotation__annotator=user),
            "abandoned": GeneProtein.objects.filter_by_genome_and_annotation(status=[5])
                .filter(current_annotation__annotator=user),
            "empty": GeneProtein.objects.filter_by_genome_and_annotation(status=[6]),  # Pas attribué à un utilisateur
            "deferred": GeneProtein.objects.filter_by_genome_and_annotation(status=[7]),  # Pas attribué à un utilisateur
            "abandoned_by_others": GeneProtein.objects.filter_by_genome_and_annotation(status=[5])
                .exclude(current_annotation__annotator=user),
            "abandoned_by_me": GeneProtein.objects.filter_by_genome_and_annotation(status=[5]).filter(current_annotation__annotator=user),
        }

        if user.role == "validator":
            geneproteins.update({
                "validated_by_me": GeneProtein.objects.filter_by_genome_and_annotation(status=[3])
                    .filter(current_annotation__validator=user),
                "rejected_by_me": GeneProtein.objects.filter_by_genome_and_annotation(status=[4])
                    .filter(current_annotation__validator=user),
                "pending_validation": GeneProtein.objects.filter_by_genome_and_annotation(status=[2])
                    .exclude(current_annotation__annotator=user),
            })
    
        return geneproteins
    


    # String representation of the object
    def __str__(self):
        return self.id

    class Meta:
        verbose_name = "Gene/Protein"
        verbose_name_plural = "Genes/Proteins"



class Gene(GeneProtein):
    TYPE = "Gene"

    start = models.IntegerField()
    end = models.IntegerField()

    # Sequence for the gene (nucleotide sequence)
    nucleotide_sequence = models.TextField(
        help_text="The nucleotide sequence of the gene.", default="ATGC"
    )

    def __str__(self):
        return f"Gene {self.id}"


class Protein(GeneProtein):
    TYPE = "Protein"

    start = models.IntegerField()
    end = models.IntegerField()

    # Sequence for the protein (amino acid sequence)
    protein_sequence = models.TextField(
        help_text="The amino acid sequence of the protein.", default="KLMK"
    )

    def __str__(self):
        return f"Protein {self.id}"


####################################################################
# Class that represents an annotation with the related information
####################################################################

class AnnotationQuerySet(models.QuerySet):
    def filter_by_status(self, status=None):
        if status is None:
            return self
        return self.filter(status__in=status) if isinstance(status, (list, tuple, set)) else self.filter(status=status)

    def filter_by_gene(self, gene):
        #gene can be either an instance of GeneProtein or a Gene
        if gene is None:
            return self

        # If gene is a single GeneProtein object, extract its id
        if isinstance(gene, GeneProtein):
            gene = gene.id

        # If gene is a list/tuple/set, extract IDs from GeneProtein objects
        if isinstance(gene, (list, tuple, set)):
            gene_ids = [g.id if isinstance(g, GeneProtein) else g for g in gene]
            return self.filter(gene_protein__id__in=gene_ids)

        # If gene is a single ID (str), apply the filter directly
        return self.filter(gene_protein__id=gene)
    def filter_by_genome(self, genome):
        return self.filter(gene_protein__chrom__genome=genome) if genome is not None else self
    
    def filter_by_annotator(self, annotator):
        return self.filter(annotator = annotator)
    
    def filter_by_validator(self, validator):
        return self.filter(validator = validator)


class AnnotationManager(models.Manager):
    def get_queryset(self):
        return AnnotationQuerySet(self.model, using=self._db)

    def filter_by_status(self, status=None):
        return self.get_queryset().filter_by_status(status)

    def filter_by_gene(self, gene, status=None):
        return self.get_queryset().filter_by_gene(gene).filter_by_status(status)

    def filter_by_genome(self, genome, status=None):
        return self.get_queryset().filter_by_genome(genome).filter_by_status(status)
    
    def annotated_by_user(self, user, status=None):
        return self.get_queryset().filter_by_annotator(user).filter_by_status(status)

    def validated_by_user(self, user, status=None):
        return self.get_queryset().filter_by_validator(user).filter_by_status(status)
    


class Annotation(models.Model):

    gene_protein = models.ForeignKey(
        "GeneProtein",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        help_text="Gene or protein to annotate",
    )

    gene = models.CharField(max_length=255)
    geneSymbol = models.CharField(max_length=255, blank = True)
    geneBiotype = models.CharField(max_length=255, blank = True)
    transcriptBiotype = models.CharField(max_length=255, blank = True)
    description = models.TextField(blank = True)
    annotation_comment = models.TextField(
        blank=True
    )
    status = models.IntegerField(choices=AnnotationState.choices, default=AnnotationState.EMPTY)

    # Metadata for the annotation
    annotator = models.ForeignKey(
        "CustomUser",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        help_text="User who created this annotation",
    )
    created_at = models.DateTimeField(default=now, help_text="Timestamp when the annotation was created.")
    submission_time = models.DateTimeField(null=True, blank=True)
    is_defer_request = models.BooleanField(default=False) #Indicates whether the annotation was submitted as a defer
    
    # Metadata for the validation
    validator = models.ForeignKey(
        "CustomUser",
        related_name="validated_annotations",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="User who validated this annotation",
    )

    validation_comment = models.TextField(
        blank=True, help_text="Optional comment or feedback on the annotation"
    )

    validation_time = models.DateTimeField(auto_now=True,null=True)

    # Manager to use filters
    objects = AnnotationManager()

    # String representation
    def __str__(self):
        if self.gene_protein:
            return f"Annotation for {self.gene_protein.id} - Status: {self.status}"
        return f"Annotation - Status: {self.get_status_display}"
    

    @staticmethod
    def get_user_annotations(user):
        """
        Returns a dictionary of a user's annotations, sorted by categories.
        """
        annotations = {
            "assigned": Annotation.objects.annotated_by_user(user, [0]),  # NOT_ANNOTATED = assigned to user, but not started
            "in_progress": Annotation.objects.annotated_by_user(user, [1]),  # IN_WORK
            "pending": Annotation.objects.annotated_by_user(user, [2]),  # PENDING
            "validated": Annotation.objects.annotated_by_user(user, [3]),  # VALIDATED
            "rejected": Annotation.objects.annotated_by_user(user, [4]),  # REJECTED
            "abandoned": Annotation.objects.annotated_by_user(user, [5]),  # ABANDONED
            ## empty and paused are not assigned to anyone
            "empty": Annotation.objects.filter_by_status([6]),  # EMPTY
            "deferred": Annotation.objects.filter_by_status([7]),  # DEFERRED
            "abandoned_by_others": Annotation.objects.filter_by_status([5]) \
                .exclude(id__in=Annotation.objects.annotated_by_user(user,[5])).values_list('id',flat=True),  # ABANDONED
        }

        if user.role == "validator":
            annotations.update({
                "validated_by_me": Annotation.objects.validated_by_user(user, [3]), #VALIDATED
                "rejected_by_me": Annotation.objects.validated_by_user(user, [4]), #REJECTED
                "pending_validation": Annotation.objects.filter_by_status([2]) \
                    .exclude(id__in=Annotation.objects.annotated_by_user(user, [2]).values_list('id', flat=True)), #PENDING
            })

        return annotations

    class Meta:
        verbose_name = "Annotation"
        verbose_name_plural = "Annotations"
        permissions = [
            ("validate_annotation", "Can validate annotations"),
            ("see_hisory_annotation", "Can view one genes annotations history"),
        ]



#2 methods to update a GeneProtein when a new associated annotation is created
@receiver(post_save, sender=Annotation)
def update_geneprotein_status_on_annotation_save(sender, instance, **kwargs):
    """
    Updates the status of the linked gene when a linked annotation is saved.
    """
    instance.gene_protein.update_current_annotation()

@receiver(post_delete, sender=Annotation)
def update_geneprotein_status_on_annotation_delete(sender, instance, **kwargs):
    """
    Updates the status of the linked gene when a linked annotation is deleted.
    """
    instance.gene_protein.update_current_annotation()


####################################################################
# Class that saves blast tasks and their status
####################################################################

class BlastTask(models.Model):
    STATUS_CHOICES = [
        ('PENDING','Pending'),
        ('RUNNING','Running'),
        ('SUCCESS', 'Success'),
        ('FAILED','Failed'),
    ]

    SEQUENCE_TYPE_CHOICES = [
        ('PROTEIN','Protein'),
        ('NUCLEOTIDE','Nucleotide')
    ]

    id = models.AutoField(primary_key=True)
    id_seq = models.CharField(max_length=100,null=True,blank=True)
    type_seq = models.CharField(max_length=10,choices=SEQUENCE_TYPE_CHOICES,default='NUCLEOTIDE')
    database = models.CharField(max_length=50)
    status = models.CharField(max_length=10,choices=STATUS_CHOICES,default='PENDING')
    result = models.TextField(null=True,blank=True)
    program = models.CharField(max_length=100,default="blastn")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"BlastTask {self.id} - id_seq : {self.id_seq} - type_seq : {self.type_seq} "

