from django.core.management.base import BaseCommand
from django.conf import settings
from annot.models import Genome, Gene, Protein, AnnotationGenome, AnnotationStatus
from annot.utils import parse, parse_allgenome
import os
import time


class Command(BaseCommand):
    help = "Load initial data into the database"

    def log_message(self, step, message, start_time=None):
        """
        Log a standardized debug message with optional timing information.
        Uses decorative formatting for clarity.
        """
        header_footer = f"{'#' * 10} {step} {'#' * 10}"  # Decorative header/footer
        print(header_footer)
        print(f"*** {message} ***")
        if start_time:
            elapsed_time = time.time() - start_time
            print(f"*** Elapsed Time: {elapsed_time:.2f}s ***")
        print(header_footer)
        print("\n")  # Add spacing for readability

    # handle method mandatory
    # called when the command is run

    def handle(self, *args, **kwargs):
        try:
            step_start = time.time()
            data_dir = os.path.join(settings.BASE_DIR, "data")
            self.log_message("START", "Initializing data loading process")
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
            self.log_message("FILES", f"Files discovered: {list(file.keys())}", step_start)
            for gfile in file:
                step_start = time.time()
                self.log_message("GENOME", f"Processing file: {gfile}")

                # Parse genome
                genome_data = parse_allgenome(file[gfile]["file_path"], isFile=True)
                self.log_message("GENOME", "Genome parsed successfully", step_start)

                # Create genome
                genome = Genome.objects.create(
                    sequence=genome_data["sequence"],
                    chromosome=genome_data["chromosome"],
                    start=genome_data["start"],
                    end=genome_data["end"],
                    strand=genome_data["strand"],
                )
                self.log_message("GENOME", "Genome created successfully", step_start)
                
                # Parse CDS and pep
                step_start = time.time()
                cds_data = parse(file[gfile]["cds_paths"], isFile=True)
                self.log_message("CDS", f"CDS data read. Total entries: {len(cds_data)}", step_start)

                pep_data = parse(file[gfile]["pep_paths"], isFile=True)
                self.log_message("PEP", f"Peptide data read. Total entries: {len(pep_data)}", step_start)

                # Create protein and gene
                step_start = time.time()
                for pep, cds in zip(pep_data, cds_data):
                    Protein.objects.create(
                        accession_number=pep["id"],
                        sequence=pep["sequence"],
                        start=pep["start"],
                        end=pep["end"],
                        genome=genome,
                    )
                    Gene.objects.create(
                        accession_number=cds["id"],
                        sequence=cds["sequence"],
                        start=cds["start"],
                        end=cds["end"],
                        genome=genome,
                    )
                self.log_message("ENTRIES", "Proteins and Genes created successfully", step_start)
                
            # Final message
            self.stdout.write(self.style.SUCCESS("Data loaded successfully"))

        except FileNotFoundError as e:
            self.stdout.write(
                self.style.ERROR(
                    f"Data files not found in {data_dir}. Please ensure genome.fa, cds.fa, and pep.fa exist."
                )
            )
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error loading data: {str(e)}"))