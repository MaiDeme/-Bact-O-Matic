from django.test import TestCase
from django.core.management import call_command
from django.conf import settings
from annot.models import Genome, Gene, Protein, Chromosome, Annotation
import os

class LoadDataTestCase(TestCase):
    def setUp(self):
        # Path to the real data directory
        self.data_dir = os.path.join(settings.BASE_DIR, 'data')

        # Ensure the data directory exists
        self.assertTrue(os.path.exists(self.data_dir))

        # Paths to the real data files
        self.genome_file = os.path.join(self.data_dir, 'Escherichia_coli_cft073.fa')
        self.cds_file = os.path.join(self.data_dir, 'Escherichia_coli_cft073_cds.fa')
        self.pep_file = os.path.join(self.data_dir, 'Escherichia_coli_cft073_pep.fa')

        # Ensure the data files exist
        self.assertTrue(os.path.exists(self.genome_file))
        self.assertTrue(os.path.exists(self.cds_file))
        self.assertTrue(os.path.exists(self.pep_file))

    def test_load_data(self):
        # Run the load_data command
        call_command('load_data')

        # Verify that the Genome entry was created
        genome = Genome.objects.first()
        self.assertIsNotNone(genome)

        chromosome = Chromosome.objects.first()
        self.assertIsNotNone(chromosome)
        self.assertTrue(len(chromosome.sequence) > 0)

        # Verify that the Gene entries were created
        genes = Gene.objects.all()
        self.assertTrue(genes.exists())
        for gene in genes:
            self.assertTrue(len(gene.id) > 0)
            self.assertTrue(len(gene.sequence) > 0)

        # Verify that the Protein entries were created
        proteins = Protein.objects.all()
        self.assertTrue(proteins.exists())
        for protein in proteins:
            self.assertTrue(len(protein.id) > 0)
            self.assertTrue(len(protein.sequence) > 0)