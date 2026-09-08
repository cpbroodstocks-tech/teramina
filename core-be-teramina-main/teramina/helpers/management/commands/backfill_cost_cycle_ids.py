"""Backfill explicit cycle identifiers on legacy CostData documents."""

from django.core.management.base import BaseCommand
from mongoengine.errors import ValidationError

from teramina.cost_data.models.cost_data_model import CostData
from teramina.cycle.models.cycle_model import Cycle


class Command(BaseCommand):
    help = "Identify legacy cycle costs stored in CostData.farm_id and backfill cycle_id."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Persist changes. Without this flag the command is a dry run.",
        )

    def handle(self, *args, **options):
        apply_changes = options["apply"]
        candidates = 0
        migrated = 0

        for cost_doc in CostData.objects(cycle_id__in=[None, ""], farm_id__nin=[None, ""]):
            try:
                cycle_exists = Cycle.objects(id=cost_doc.farm_id).only("id").first()
            except (ValidationError, ValueError):
                cycle_exists = None
            if not cycle_exists:
                continue

            candidates += 1
            if apply_changes:
                cost_doc.cycle_id = cost_doc.farm_id
                cost_doc.farm_id = None
                cost_doc.save()
                migrated += 1

        mode = "applied" if apply_changes else "dry-run"
        self.stdout.write(
            self.style.SUCCESS(
                f"CostData cycle backfill ({mode}): candidates={candidates}, migrated={migrated}"
            )
        )
