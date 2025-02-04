from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from annot.models import Annotation

class Command(BaseCommand):
    help = "Initializes groups and permissions for the application"

    def handle(self, *args, **kwargs):
        # Create groupes
        reader_group, _ = Group.objects.get_or_create(name="Reader")
        annotator_group, _ = Group.objects.get_or_create(name="Annotator")
        validator_group, _ = Group.objects.get_or_create(name="Validator")

        # Permissions for annotations
        annotation_content_type = ContentType.objects.get_for_model(Annotation)

        can_add_annotation = Permission.objects.get(codename="add_annotation")
        can_validate_annotation = Permission.objects.get(codename="validate_annotation")
        can_see_hisory_annotation = Permission.objects.get(codename="see_hisory_annotation")

        # Assign permissions to groups
        annotator_group.permissions.add(can_add_annotation)
        annotator_group.permissions.add(can_see_hisory_annotation)
        validator_group.permissions.add(can_add_annotation)
        validator_group.permissions.add(can_see_hisory_annotation)
        validator_group.permissions.add(can_validate_annotation)

        self.stdout.write(self.style.SUCCESS("Groups and permissions initialized !"))
