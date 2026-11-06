"""Run or export a versioned research experiment without a queue."""
import json

from django.core.management.base import BaseCommand, CommandError

from teramina.research.schemas import ExperimentRequest, RSIRequest
from teramina.research.services import create_run, execute_run, run_summary


class Command(BaseCommand):
    help = "Execute a local research run from an owned dataset snapshot"

    def add_arguments(self, parser):
        parser.add_argument("--user-id", required=True)
        parser.add_argument("--snapshot-id", required=True)
        parser.add_argument("--horizon", type=int, default=7)
        parser.add_argument("--measured-only", action="store_true", help="Exclude non-measured history and targets")
        parser.add_argument("--generations", type=int, default=1)
        parser.add_argument("--target", default="abw_g")
        parser.add_argument("--rsi", action="store_true", help="Run recursive agent-configuration research with matched controls")
        parser.add_argument("--seed-agent-id", help="Continue or roll back to a version from a completed RSI run")
        parser.add_argument("--proposer", choices=["deterministic", "anthropic"], default="deterministic")

    def handle(self, *args, **options):
        try:
            if options["seed_agent_id"] and not options["rsi"]:
                raise ValueError("--seed-agent-id requires --rsi")
            arguments = dict(snapshot_id=options["snapshot_id"], horizon=options["horizon"],
                             generations=options["generations"], target=options["target"], proposer=options["proposer"],
                             measured_only=options["measured_only"])
            request = RSIRequest(**arguments, seed_agent_id=options["seed_agent_id"]) if options["rsi"] else ExperimentRequest(**arguments)
            run = create_run(options["user_id"], request)
            execute_run(run.id)
            run.reload()
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(run_summary(run, detail=True), indent=2))
        if run.status != "completed":
            raise CommandError(run.error or run.status)
