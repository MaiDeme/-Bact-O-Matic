from django.db import models
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.fields import GenericRelation
from jsonschema import ValidationError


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
    validator = models.ForeignKey("Profile", on_delete=models.CASCADE)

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
        'Profile',  # Refers to the User mode !!!!!!!!!!!!!!!!!!!!!!!!!!!!     can be modified by ANAKIM/NOEMIE ONCE THEIR PART IS DONE   !!!!!!!!!!!!!!!!!!!!!!!!!!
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

    # Generic relation to allow this model to include comments using the AnnotationStatus model
    comments = GenericRelation(
        'AnnotationStatus'  # Annotation status model has been defined above
    )

    def __str__(self):
        return self.species

    class Meta:
        verbose_name = "Annotation Genome"  
        verbose_name_plural = "Annotation Genomes"  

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
    strand = models.IntegerField(
        help_text = "Indicates the strand (forward or reverse)"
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

#####################################################
# Class that represents the user profile (dummy class to avoid error)
# ###################################################
#TODO
class Profile(models.Model):
    user = models.CharField(max_length=255)