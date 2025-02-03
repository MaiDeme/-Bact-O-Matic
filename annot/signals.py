from django.db.models.signals import post_save
from django.dispatch import receiver
from django.apps import apps

from django.db import models
from annot.models import Gene, Protein, Annotation
from .constants import AnnotationState

def disable_signals():
    post_save.disconnect(receiver=update_genome_on_annotation_save, sender=Annotation)

def enable_signals():
    post_save.connect(receiver=update_genome_on_annotation_save, sender=Annotation)

@receiver(post_save, sender='annot.Annotation')
def update_genome_on_annotation_save(sender, instance, **kwargs):
    """
    Update the genome status when an annotation is saved.
    """
    
    GeneProtein = apps.get_model('annot', 'GeneProtein')
    Annotation = apps.get_model('annot', 'Annotation')
    Genome = apps.get_model('annot', 'Genome')

    if instance.gene_protein and instance.gene_protein.chrom:
        genome = instance.gene_protein.chrom.genome  
        if genome:
            genes_proteins = GeneProtein.objects.filter(chrom__genome=genome)

            for gene_protein in genes_proteins:
                # Get all annotations for the gene/protein
                annotations = Annotation.objects.filter(gene_protein=gene_protein)
                # if no annotations exists
                if not annotations.exists():
                    genome.status = Genome.State.BLANK
                    break
                elif not all(annotation.status == AnnotationState.VALIDATED for annotation in annotations):
                    genome.status = Genome.State.IN_WORK
                    break
                else:
                    genome.status = Genome.State.VALIDATED
            genome.save()
