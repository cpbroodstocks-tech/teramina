"""Read-only operational counts, with no observation or report text."""
import json
from datetime import datetime
from collections import Counter
from django.core.management.base import BaseCommand
from teramina.agent.models.agent_model import ControlLoopRecord
from teramina.advisory.models.advisory_model import AdvisoryCase, AdvisoryReport, RetainerCadence
from teramina.billing.models.billing_model import CommercialInvoice


class Command(BaseCommand):
    help = "Report follow-up, advisory and manual invoice workflow counts; not causal farm outcomes."

    def handle(self, *args, **options):
        loops = list(ControlLoopRecord.objects.only("status", "outcome_status", "next_check_at"))
        closed = [loop for loop in loops if loop.status == "closed"]
        turnaround = []
        for report in AdvisoryReport.objects(status="delivered"):
            case = AdvisoryCase.objects(id=report.case_id).first()
            if case and report.delivered_at:
                turnaround.append((report.delivered_at - case.created_at).total_seconds() / 3600)
        invoice_counts = Counter(invoice.status for invoice in CommercialInvoice.objects.only("status"))
        result = {"as_of": datetime.utcnow().isoformat() + "Z", "total_actions": len(loops),
                  "closed_actions": len(closed), "outcomes": dict(Counter(loop.outcome_status for loop in closed)),
                  "overdue_actions": sum(loop.status != "closed" and loop.next_check_at is not None and loop.next_check_at < datetime.utcnow() for loop in loops),
                  "follow_up_completion_rate": len(closed) / len(loops) if loops else None,
                  "mean_advisory_turnaround_hours": sum(turnaround) / len(turnaround) if turnaround else None,
                  "invoices_by_status": dict(invoice_counts),
                  "paid_invoice_fraction": invoice_counts["paid"] / sum(invoice_counts.values()) if invoice_counts else None,
                  "due_retainer_reviews": RetainerCadence.objects(status="active", next_review_at__lte=datetime.utcnow()).count(),
                  "limitation": "Workflow counts do not establish causal changes in crop performance or profit."}
        self.stdout.write(json.dumps(result, sort_keys=True))
