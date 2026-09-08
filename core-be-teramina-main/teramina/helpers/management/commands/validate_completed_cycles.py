"""Export, quality-check, and backtest completed production cycles."""

import json
import hashlib
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from teramina.harvest.models.harvest_record_model import HarvestRecord
from teramina.scientific_validation.backtesting import (
    aggregate_backtest_predictions,
    backtest_growth,
    backtest_operational_series,
)
from teramina.scientific_validation.services import (
    export_completed_cycle,
    validate_completed_cycle,
)


class Command(BaseCommand):
    help = "Generate a versioned completed-cycle quality and growth-baseline report."

    def add_arguments(self, parser):
        parser.add_argument(
            "--cycle-id",
            action="append",
            dest="cycle_ids",
            help="Cycle to evaluate. Repeat for multiple cycles; defaults to cycles with harvest records.",
        )
        parser.add_argument("--include-demo", action="store_true", help="Include synthetic/demo cycles; never count these as field evidence.")
        parser.add_argument("--output", help="Optional JSON report path.")
        parser.add_argument(
            "--include-data",
            action="store_true",
            help="Include versioned completed-cycle exports in the report.",
        )

    def handle(self, *args, **options):
        cycle_ids = options["cycle_ids"] or list(
            HarvestRecord.objects.distinct("cycle_id")
        )
        if not cycle_ids:
            raise CommandError("No cycle IDs or harvest records were found")

        report = {
            "report_version": "scientific-validation-v2",
            "cycles": [],
        }
        aggregate_predictions = []
        eligible_cycles = []
        for cycle_id in cycle_ids:
            dataset = export_completed_cycle(cycle_id)
            if dataset.cycle.get("demo_scenario") and not options.get("include_demo"):
                report["cycles"].append({"cycle_id": cycle_id, "excluded": "demo_or_synthetic"})
                continue
            quality = validate_completed_cycle(dataset)
            growth_backtest = {"metrics": [], "predictions": []}
            operational_backtest = {"metrics": [], "predictions": []}
            if quality.eligible_for_backtest:
                growth_backtest = backtest_growth(dataset)
                operational_backtest = backtest_operational_series(dataset)
                eligible_cycles.append(dataset)
                for prediction in (
                    growth_backtest["predictions"]
                    + operational_backtest["predictions"]
                ):
                    aggregate_predictions.append(
                        {**prediction, "farm_id": dataset.cycle.get("farm_id")}
                    )
            cycle_report = {
                "cycle_id": cycle_id,
                "dataset_fingerprint": hashlib.sha256(dataset.model_dump_json(exclude={"exported_at"}).encode()).hexdigest(),
                "quality": quality.model_dump(mode="json"),
                "growth_backtest": growth_backtest,
                "operational_backtest": operational_backtest,
            }
            if options["include_data"]:
                cycle_report["dataset"] = dataset.model_dump(mode="json")
            report["cycles"].append(cycle_report)

        farm_counts = {}
        for dataset in eligible_cycles:
            farm_id = dataset.cycle.get("farm_id") or "unknown"
            farm_counts[farm_id] = farm_counts.get(farm_id, 0) + 1
        known_farms = {farm_id for farm_id in farm_counts if farm_id != "unknown"}
        limitations = []
        if len(known_farms) < 2:
            limitations.append("Fewer than two known farms; external-farm validation is unavailable")
        if not any(count >= 2 for count in farm_counts.values()):
            limitations.append("No farm has multiple eligible cycles for repeat-cycle evaluation")
        if not aggregate_predictions:
            limitations.append("No eligible checkpoint/horizon predictions were generated")
        limitations.append("Domain acceptance thresholds are not yet configured")
        report["aggregate_metrics"] = aggregate_backtest_predictions(
            aggregate_predictions
        )
        report["evidence_summary"] = {
            "requested_cycle_count": len(cycle_ids),
            "eligible_cycle_count": len(eligible_cycles),
            "excluded_cycle_count": len(cycle_ids) - len(eligible_cycles),
            "known_farm_count": len(known_farms),
            "eligible_cycles_by_farm": farm_counts,
            "external_farm_holdout_possible": len(known_farms) >= 2,
            "repeat_cycle_within_farm_possible": any(
                count >= 2 for count in farm_counts.values()
            ),
            "acceptance_thresholds_configured": False,
            "limitations": limitations,
        }

        serialized = json.dumps(report, indent=2, sort_keys=True)
        if options["output"]:
            output_path = Path(options["output"]).expanduser().resolve()
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(serialized + "\n", encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Wrote {output_path}"))
        else:
            self.stdout.write(serialized)
