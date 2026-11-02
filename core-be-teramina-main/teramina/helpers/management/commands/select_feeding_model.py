"""Explicitly select an evaluated artifact for experimental comparisons."""
from django.core.management.base import BaseCommand, CommandError
from teramina.feeding.models.feeding_ml_model import FEATURE_CONTRACT, FeedingModelArtifact


class Command(BaseCommand):
    help = "Select a grouped-evaluation feeding model for experimental comparisons (dry run by default)."

    def add_arguments(self, parser):
        parser.add_argument("version")
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        artifact = FeedingModelArtifact.objects(version=options["version"]).first()
        if not artifact or artifact.metrics.get("feature_contract") != FEATURE_CONTRACT:
            raise CommandError("A compatible grouped-evaluation artifact is required")
        self.stdout.write(f"Experimental comparison: {artifact.version}; split={artifact.metrics.get('split_kind')}")
        if options["apply"]:
            FeedingModelArtifact.objects(is_active=True).update(set__is_active=False)
            artifact.is_active = True
            artifact.save()
