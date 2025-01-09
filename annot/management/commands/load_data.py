from django.core.management.base import BaseCommand
from django.conf import settings
from annot.models import Genome, Gene, Protein, AnnotationGenome, AnnotationStatus
from annot.utils import parse, parse_allgenome
import os


class Command(BaseCommand):
    help = "Load initial data into the database"

    # handle method mandatory
    # called when the command is run

    def handle(self, *args, **kwargs):
        try:
            # Path of initial data
            data_dir = os.path.join(settings.BASE_DIR, "data")
            file = {}
            # Loop through the files in data directory
            for filename in os.listdir(data_dir):
                if filename.endswith(".fa"):
                    file_path = os.path.join(data_dir, filename)
                    if not "_cds" in filename and not "_pep" in filename:
                        file[filename] = {
                            "file_path": file_path,
                            "cds_paths": file_path.replace(".fa", "_cds.fa"),
                            "pep_paths": file_path.replace(".fa", "_pep.fa"),
                        }
            for gfile in file:
                genome_data = parse_allgenome(file[gfile]["file_path"], isFile=True)
                genome = Genome.objects.create(
                    sequence=genome_data["sequence"],
                    chromosome=genome_data["chromosome"],
                    start=genome_data["start"],
                    end=genome_data["end"],
                    strand=genome_data["strand"],
                )
                cds_data = parse(file[gfile]["cds_paths"], isFile=True)
                pep_data = parse(file[gfile]["pep_paths"], isFile=True)

                for pep, cds in zip(pep_data, cds_data):
                    Protein.objects.create(
                        accession_number=pep["id"],
                        sequence=pep["sequence"],
                        start=pep["start"],
                        end=pep["end"],
                        strand=pep["strand"],
                        genome=genome,
                    )
                    Gene.objects.create(
                        accession_number=cds["id"],
                        sequence=cds["sequence"],
                        start=cds["start"],
                        end=cds["end"],
                        strand=cds["strand"],
                        genome=genome,
                    )
            self.stdout.write(self.style.SUCCESS("Data loaded successfully"))

        except FileNotFoundError as e:
            self.stdout.write(
                self.style.ERROR(
                    f"Data files not found in {data_dir}. Please ensure genome.fa, cds.fa, and pep.fa exist."
                )
            )
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error loading data: {str(e)}"))
