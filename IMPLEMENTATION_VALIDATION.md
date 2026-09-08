# Trustworthy operations implementation

Updated: 2026-09-08. This record covers local implementation, not deployment or field validation.

## Delivered behavior

- Shared dated cycle state for Today, feeding and current Mnemon tools. Zero is preserved; missing, conflicting, derived and stale inputs remain identifiable. Freshness is a provisional product rule: water/feed today or yesterday, ABW/population within seven days. Farm timezone defaults to Asia/Jakarta; DOC 1 is the start date.
- Feeding suggestions require usable ABW, population, DO and NH3. Explicit assumed scenarios are separate from observations. Results retain input fingerprints and snapshots; source corrections generate new records. ML comparisons receive environmental adjustment and never automatically replace the rule suggestion.
- Recommendation confidence is not inferred from R². ML artifacts use complete farm/cycle partitions, pre-decision features, and explicit operator selection. Reports describe historical feeding imitation rather than improved decisions.
- Action confirmation requires a next check in the feeding and shared confirmation UI. Actions support retry identifiers and rescheduling. Unknown outcomes remain unresolved. Outcome memories identify farmer reports and unverified causation.
- Mnemon recommendation cards require fresh, exact tool references. Streaming text is buffered until validation. Invalid structured recommendations become measurement requests. This validates provenance and structure, not agronomic correctness.
- Advisory intake preserves farm evidence and selected feeding scenarios. Delivered action-plan items can create confirmed follow-ups. Retainer reviews are ordered by due date; investor scores are labeled expert assessments. Content citations retain version/hash/snippet metadata.
- Historical validation exports include action/outcome records, input fingerprints and demo exclusion by default. Harvest outputs expose experimental status, assumptions and source dates.

## Operator commands

Run from `core-be-teramina-main` with an explicitly selected environment/database:

```sh
.venv/bin/python manage.py validate_completed_cycles --output /private/tmp/cycle-validation.json
.venv/bin/python manage.py select_feeding_model VERSION
.venv/bin/python manage.py operational_evidence_report
```

`select_feeding_model` is dry-run by default. `--apply` selects only a compatible grouped-evaluation artifact for experimental comparisons. Training does not promote artifacts. `--include-demo` is only for synthetic verification; it does not create field evidence.

Existing cost-cycle migration remains dry-run first: inspect `backfill_cost_cycle_ids`, review ambiguous mappings, then apply in the intended deployment. No live migration was performed in this implementation.

## Build budget

Production builds use Terser (already present in the Yarn lockfile and now an explicit dev dependency) to keep the expanded UI within the existing 3 MiB total and 500 KiB per-chunk JavaScript budgets. Budgets were not raised.

## Compatibility and rollout

1. Deploy additive backend fields and endpoints, then the frontend. Legacy records remain readable and are not assigned invented observation dates or calibrated confidence.
2. Inspect current-data completeness before inviting users to numerical scenarios. Unknown provenance remains explicit for legacy measurements.
3. Compare new model outputs offline. Preserve experimental labels regardless of backtest fit.
4. Verify existing manual invoices/access, reports, private files, revisions and benchmark consent before commercial rollout.
5. Preserve rollback artifacts and verify worker/Beat schedules after deployment.

## External gates still requiring evidence

- Authenticated Firebase browser journey with seeded owned farm data.
- Real Google Sheets updates/deletes, validation feedback, revoked access and stale preview recovery.
- Storage and report delivery; manual payment/access journey with an operator.
- Backup restore, failure-injected rollback, alert delivery and worker/Beat checks.
- Historical evaluation on an approved real dataset; pre-registered domain acceptance thresholds.
- Prospective supervised pilot. Historical tests do not establish calibrated uncertainty, safe prescriptions, optimality or profitability improvements.

## Future pilot protocol

Before starting, name the participating farms, qualified reviewer, data owner and incident contact. Collect baseline daily recording effort and the operator's intended decisions before showing suggestions. Run model decisions in shadow mode first. Record disagreement, missing measurements, operational feasibility, action/recheck completion and reported response. Compare predictive performance on whole unseen cycles; assess causal crop effects only through a separately approved prospective design. Do not combine synthetic records with farm outcome evidence.

## Local verification

Baseline before edits: 414 backend tests passed.

Final local results:
- Backend: 429 tests passed; 59.93% statement coverage (57% floor).
- Frontend: 193 tests passed across 36 files; 39.96% statements/lines, 63.96% branches, 48.88% functions; existing coverage floors passed.
- Frontend typecheck and lint passed.
- Production build and bundle check passed: 3,115,416 bytes total JavaScript; 464,628-byte largest chunk.
- Django deployment checks passed with the CI-style environment; no live service health was inferred.
- `git diff --check` passed.

Existing MongoEngine/Pandas deprecation and copy warnings remain; the build reports an old Browserslist dataset. Caches and coverage output are not source deliverables. Local mocked tests do not satisfy the external gates above.
