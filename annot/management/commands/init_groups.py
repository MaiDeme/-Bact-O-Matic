from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from annot.models import AnnotationGenome

class Command(BaseCommand):
    help = "Initializes groups and permissions for the application"

    def handle(self, *args, **kwargs):
        # Create groupes
        reader_group, _ = Group.objects.get_or_create(name="Reader")
        annotator_group, _ = Group.objects.get_or_create(name="Annotator")
        validator_group, _ = Group.objects.get_or_create(name="Validator")

        # Permissions for annotations
        annotation_content_type = ContentType.objects.get_for_model(AnnotationGenome)

        can_add_annotation = Permission.objects.get(codename="add_annotationgenome")
        can_validate_annotation = Permission.objects.get(codename="validate_annotationgenome")

        # Assign permissions to groups
        annotator_group.permissions.add(can_add_annotation)
        validator_group.permissions.add(can_add_annotation)
        validator_group.permissions.add(can_validate_annotation)

        self.stdout.write(self.style.SUCCESS("Groups and permissions initialized !"))
