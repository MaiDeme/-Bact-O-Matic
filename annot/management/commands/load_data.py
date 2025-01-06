from django.core.management.base import BaseCommand
from django.conf import settings
from annot.models import Genome, GeneProtein, AnnotationGenome, AnnotationStatus
from annot.utils import parse,parse_allgenome
import os
class Command(BaseCommand):
    help = "Load initial data into the database"

    # handle method mandatory
    # called when the command is run
    
    def handle(self, *args, **kwargs): 
        try:
            # Path of initial data
            data_dir = os.path.join(settings.BASE_DIR,'data')
            genome_file = []
            cds_files = []
            pep_files = []
            # Loop through the files in data directory
            for filename in os.listdir(data_dir):
                print(filename)
                if filename.endswith(".fa"):
                    file_path = os.path.join(data_dir, filename)
                    print(file_path)
                    if not "_cds" in filename and not "_pep" in filename:
                        # genome file
                        genome_data = parse_allgenome(file_path,isFile=True)
                        genome = Genome.objects.create(sequence=genome_data)
                    elif "_cds" in filename:
                        # cds file
                        cds_data = parse(file_path,isFile=True)
                        
                    elif "_pep" in filename:
                        # pep file
                        pep_data = parse(file_path,isFile=True)

                    for cds, pep in zip(cds_data, pep_data):
                        GeneProtein.objects.create(
                            accession_number = cds['id'],
                            sequence = cds['sequence'],
                            start = cds['start'],
                            end = cds['end']
                        )
            self.stdout.write(self.style.SUCCESS("Data loaded successfully"))

        except FileNotFoundError as e:
                self.stdout.write(
                    self.style.ERROR(f"Data files not found in {data_dir}. Please ensure genome.fa, cds.fa, and pep.fa exist.")
                )
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error loading data: {str(e)}"))

