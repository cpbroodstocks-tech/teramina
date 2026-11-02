# OBSERVATIONS-01 — Dated observations and Sheets reconciliation

2026-09-27 · Chief of Staff: parent agent · DATA-01 and DATA-02.

**Work brief**

- Problem: an operator can see an old carried-forward reading labeled fresh, an earlier estimate influenced by a later sample, or stale feed after correcting a Sheets cell to zero.
- Outcome: distinguish recorded observations from completed model inputs; preserve explicit zero; reconcile source-owned feed without changing manual records or destroying another tab's observations.
- Authorization: user's instruction to proceed with council work, local reversible implementation and synthetic verification. No production or external farm services.
- DATA-01 writer: PLATFORM (`engineering_delivery`), CSV/XLSX import, shared dated state and dedicated regressions; SCIENCE consulted through independent challenge.
- DATA-02 writer: PLATFORM/DOMAIN assignment (`mission_operations`), Sheets ingestion, necessary feed ownership fields and dedicated regressions. This assignment does not confer qualified agronomy credentials.
- Independent reviewer: VERIFY/SCIENCE (`evaluation_learning`), read-only contract challenge and test execution.
- Chief: integration, compatibility decisions, this record and backlog. One writer per overlapping source file.
- Chief additionally owns the ML feature reader and its dedicated historical-observation regressions; the independent verifier reviews these changes too.
- Status: closed for requested local scope.
- Completion level: locally_verified.

**Contract under implementation**

Keep existing completed model inputs compatible with regeneration. Record per-metric observation metadata before completion; an imputed value must not become a new observation on the completed row's date. Operational state uses genuine source observations, including their date and provenance, and excludes model population/biomass without dependency timing sufficient to support an as-of claim. Retrospective mathematical completion remains available to its existing model consumers; causal model rebuilding and legacy recommendation-path adoption are separate work.

The metadata contract uses canonical metric keys and `is_observation`, original `value`, `observed_at`, `date_source`, `provenance` and `source`. Missing source cells remain explicit non-observations even though numeric model inputs are completed. Original SR values survive normalization/clipping/cumulative-minimum adjustment in metadata. Same-day means from real morning/afternoon readings are identified as derived observations. The shared `observation_row()` helper restores original values and aliases without rewriting the completed inputs.

ML extraction uses this observation view, days strictly before the decision, and date/DOC consistency in the configured farm calendar. A later sample cannot supply an earlier interpolated ABW, a backfilled stocking count or sensor average. Import tests additionally show that a later-sample-dependent stubbed `ResultData` estimate is excluded with an explicit `unverified_derived_lineage` issue. This proves the state boundary, not numerical correctness of the full retrospective model.

For DAILY_LOG, explicit numeric zero remains zero or is visibly rejected by existing field validation. Blank feed removes that row's owned observation/contribution; an absent whole row does nothing without an explicit delete marker. Source identity must distinguish tabs and feed records. Numeric daily totals conflicting with manual/untagged feed records are visibly rejected before source/feed writes. Explicit deletion removes only source-owned fields and records, preserving same-date sampling and mortality. Legacy ownership is not guessed from ration number zero.

New feed ownership is `(cycle, source, spreadsheet_id, sheet_row_id)`; tab markers preserve ownership within merged daily/sampling/mortality rows. Realized kilograms do not overwrite the `feed_ration` percentage. A Sheets aggregate has no fabricated ration percentage. Manual add/edit on a Sheets-managed DOC rejects before mutation or derived recalculation, including editing a Sheets-owned record through the manual endpoint. Clearing the Sheet feed observation permits subsequent manual entry. Invalid or nonfinite numeric text is rejected rather than treated as a destructive blank. Preview and apply inspect the same ownership conflicts.

The XLSX parser previously tested cost columns after completion had inserted them, then raised unconditionally for that branch. The scoped fix checks original columns and supports both supplied daily costs and separate cost sheets. Date completion now fills only missing dates, retaining contradictory recorded dates for the state consistency check.

**Acceptance**

- CSV and XLSX: September18 reading does not become a fresh September27 observation; sparse ABW has no invented daily observations/trend; later samples do not change earlier operational state.
- Observation metadata distinguishes missing, measured and transformed/imputed inputs, retaining real source dates. Model regeneration compatibility survives.
- Sheets: explicit DO/temperature averages of zero never silently become the morning/afternoon mean; feed correction to zero updates the owned realization and totals; blanks, absent rows and deletion have distinct behavior.
- Mixed-tab observations and unrelated/manual feed records survive correction/deletion. Ambiguous legacy collisions are reported, including preview behavior.
- Red reproductions, independent review, focused tests, integrated backend suite and source identity checks on final files.

**Limits and later dependencies**

Previously stored completed rows without provenance cannot be reconstructed reliably from their filled values; original-file reimport or reviewed migration is required. No invented dates or production rewrite. Existing freshness limits remain provisional product rules. DATA-03 derived-result revision/invalidation, DATA-04 BSON UUID configuration and ADVICE-01 legacy recommendation consumers remain separate queue items. Local fixtures do not verify live Google Sheets or actual MongoDB behavior.

ML features use a new versioned contract. Existing `pre-decision-v2` artifacts must not consume the changed inputs; prediction falls back until an artifact is retrained and reviewed under the observation contract. No model is trained or promoted in this work package. Legacy unknown observations still require data review rather than being declared causal by a version string.

Existing Sheets feed records lack the new ownership fields. Corrections conflicting with these records reject visibly; an operator must review source ownership and totals before a separately scoped migration or reimport. Existing merged rows without tab ownership likewise cannot be safely deleted automatically. There is no production migration in this package. Live multi-document writes are not made transactional here; derived refresh, failure recovery and source-revision agreement remain DATA-03 work.

**Evidence and learning**

Baseline ML regressions use the actual completion function, MongoEngine storage and feature reader with at least ten earlier rows. At a DOC12 decision, a day20 ABW of20 produced an invented current ABW of11; changing the later sample to40 changed that earlier feature to21.526315789473685. All three source-feature cases failed before the fix. A fourth case reproduced the old artifact contract reaching the changed feature extractor.

The Sheets writer reproduced fourteen failures using real local document models with Google API calls mocked, including explicit average zero, zero/blank feed reconciliation, recommendation overwrite, ownership collisions, date movement and mixed-tab deletion.

**Implemented files and identity**

The [twelve-file source manifest](OBSERVATIONS-01-files.sha256) records final application/test identities. Verify it from repository root with `shasum -a 256 -c council/work/OBSERVATIONS-01-files.sha256`. Previous authentication and cycle-ownership fixes remain in the shared uncommitted workspace; this package adds a feed-source guard to the previously corrected feeding service.

- Import/shared state: `cycle_data_service.py`, `cycle_state.py`, `tests/test_observation_import.py`.
- Sheets/feeding ownership: `sheet_service.py`, `feed_realization_model.py`, scoped `feed_realization_service.py` guard, `tests/test_sheet_observation_reconciliation.py` and updated ownership fixtures in `test_google_sheets.py`.
- ML compatibility: `feeding_ml_service.py`, shared contract in `feeding_ml_model.py`, `select_feeding_model.py`, `tests/test_ml_observation_features.py`.

Writer evidence: DATA-01 targeted43 passed; DATA-02 related179 passed, then final transition/authorization67 passed. Chief's ML/operational14 passed. Independent combined146 passed before the final manual-source guard. VERIFY then independently inspected the final guard and ran the full final-source backend suite: **541 passed, 30 warnings in29.82s**. Whitespace checks pass, and all twelve manifest entries match.

| Acceptance boundary | Final result |
|---|---|
| Actual CSV/XLSX parsing and persistence | PASS: September18 DO remains dated September18 and stale at September27; completed numeric input remains available |
| Earlier state and source values | PASS: later ABW perturbation cannot change earlier measured ABW; original SR and conflicting dates remain visible; model population/biomass excluded with a lineage issue |
| Historical ML and model compatibility | PASS: original predecision values and CSV aliases, missing backfilled stocking/sensors, date/DOC conflict rejection, farm calendar boundary and old/new artifact selection |
| Zero, blank and absence | PASS: explicit water zero visibly rejected under existing bounds; owned feed zero reconciles; blank removes only owned contribution; absent row is no-op |
| Ownership and deletion | PASS: manual/legacy conflicts rejected; date moves and duplicate identities/DOC checked; daily/sampling/mortality deletion preserves other owned observations and metadata |
| Existing manual feeding interaction | PASS: same-DOC source conflict denied before source/derived effects; separate DOC still works; clearing Sheet feed allows manual entry; prior cycle authorization preserved |
| Independent integrated verification | PASS: full541 backend tests, final review, clean whitespace and final source identities |

Reproducible commands from the respective repository directories:

```text
# core-be-teramina-main/
.venv/bin/python -m pytest -q tests/test_observation_import.py tests/test_cycle_state.py tests/test_data_validation.py tests/test_operational_integrity.py
43 passed

.venv/bin/python -m pytest -q tests/test_ml_observation_features.py tests/test_operational_integrity.py
14 passed

.venv/bin/python -m pytest -q
541 passed, 30 warnings in 29.82s  # Independently executed by VERIFY

# Repository root
git diff --check
passed

shasum -a 256 -c council/work/OBSERVATIONS-01-files.sha256
all12 entries match
```

Tests use real local MongoEngine services backed by mongomock, actual CSV/XLSX file parsing and synthetic observations. Google API calls and external model/vector services are mocked; importer model generation is stubbed to challenge the lineage boundary. ML fixtures capture the real precompletion metadata and attach it as the importer does after the numeric pipeline. Actual numerical-model efficacy, Google Sheets, production MongoDB and customer operation are not verified. The full run includes the prior authentication/ownership regressions. Existing backend warnings remain; no frontend code changed in this package, so frontend checks were not repeated.

**Learning LRN-03**

- Failure: a row date alone was treated as evidence that every value on that row was observed then. Truthiness also collapsed recorded zero into missing input, and DOC alone was treated as feed-source ownership.
- Missed detectors: actual file parsing/persistence, later-sample perturbation, metadata-authoritative feature extraction, zero-to-blank transitions, mixed-tab deletion and post-import manual operations.
- Adopted correction: source-observation metadata and source-owned reconciliation, with regression fixtures exercising the real document services and independent contract review.
- Independent challenge strengthened fixtures: at least ten predecision rows prevent the ML sufficiency guard from masking leakage; alias checks exercise actual CSV names; a non-Jakarta calendar case reproduced the initial hardcoded-calendar error; old/new model selection is tested through the actual dry-run command; malformed numeric text cannot erase feed; BSON datetime/date-string collisions and reciprocal tab deletion are covered.
- Compatibility inspection found two necessary adjoining fixes: the existing XLSX cost-selection failure and the model selector's old contract string. Both received scoped regressions. A proposed partial sum of known feed percentages was rejected in favor of explicit source-conflict handling before mutation.
- Revalidation: rerun these fixtures on import, metadata, source-identity or feature-contract changes. VERIFY should retain new adversarial cases rather than tuning the assertions to a candidate. Review the next two ingestion/decision packages for recurrence and reopen this item if a copied value becomes a fresh observation or an ownership conflict changes records.
- No permissions, biological thresholds, agent authority or production policy were expanded. Repeated holdouts used during repair are now regression cases; new evaluation cases must be chosen for later model promotion.

**Next queue**

DATA-03 must reconcile or visibly invalidate derived dashboards/forecasts after Sheets corrections/deletions, with source revision and failure/retry evidence. DATA-04 addresses UUID BSON persistence. ADVICE-01 adopts the dated contract in legacy recommendation paths. MISSION-01 customer validation remains pending.
