# TRUST-01 — Farm ownership boundaries

2026-09-27 · Chief of Staff: parent agent · Requested scope: local implementation and verification.

**Work brief**

- Problem: a farm operator correcting a feeding record or requesting an insight must not alter or retrieve another farm's records through a mismatched identifier.
- Outcome: the server enforces the authorized cycle at the child-record and model-tool boundaries before effects or reads.
- Baseline: the current source matches audit findings #1 and #11. The feeding controller checks cycle ownership but the service queries/updates a ration by ID alone. Insight tool dispatch accepts model-provided cycle IDs after the controller authorizes only the initial cycle.
- Scope: AUTH-01 and AUTH-04, related meaningful regressions, independent review and backend integration checks. Session/token policy and ingestion defects remain separately assigned work.
- Authorization: user's instruction to proceed with the council; reversible local implementation and verification. Production release is outside this work package.
- Owner: SECURITY, assigned to `engineering_delivery`; consulted platform/AI boundaries use current source.
- Verifier: `evaluation_learning`, read-only independent review and decisive test execution.
- Mission consultation: `mission_operations`, PRODUCT/DOMAIN/ECON repository-grounded brief; customer evidence is pending.
- File ownership: SECURITY owns the feeding service, insight service and its named regression file. Chief owns this work record and council status updates. No concurrent writers to shared application files.
- Invariants: authorized cycle constrains child reads/writes; model input cannot expand tool scope; denied requests preserve source and derived data; legitimate owned operations retain behavior.
- Acceptance: reproduce the original boundary violations; reject foreign ration before update/recompute; reject foreign tool cycle before dispatch; verify valid paths and model/SSE exclusion; pass affected regressions and full backend suite on the integrated diff.
- Budget: one bounded work package, three specialist slots; no paid model calls, external data or infrastructure changes. Revisit scope only if source evidence exposes a necessary dependency.
- Status: closed for requested local scope.
- Completion level: locally_verified.

**Decision**

Use existing controller ownership checks and bind all single-cycle insight tools to the server-selected cycle. Cross-cycle tool access is unnecessary for the current insight request. Keep the fix at the service/dispatcher boundary so a later failure or model instruction cannot bypass it. Follow existing response conventions rather than broadening the API contract.

**Evidence and result**

Baseline commit: `6800b31263018984987a99dc599d87e3ad799d62`. Changes are uncommitted. Source SHA-256 identities at verification:

| File | SHA-256 |
|---|---|
| `feeding/services/feed_realization_service.py` | `b6e94cd3f42d431a482ce9351779bf022daab517770afeae3fbaa81fb0c38284` |
| `summarize/services/insight_service.py` | `7adfc186be67fd0cbf6d44efbe5206bc99306eb4a96c8b33bf84421cd31a7a85` |
| `tests/test_feeding_insight_authorization.py` | `ec4443d90227f76c319b9dadeb12a364fc725ccf6fc2de48a516a6a7609c1214` |

**Reproduced baseline behavior**

SECURITY's failing regressions demonstrated a foreign ration changing feed from 10 to 99 before an injected recomputation error returned 400; a missing ration raised AttributeError; the real controller/stream path invoked a model-selected foreign tool. The legitimate feeding path also persisted its update then failed response validation because `DataSuccessSchema.payload` requires a dictionary. These are synthetic local reproductions; dispatcher tests failing solely because of the newly required signature are not counted as exploit evidence. Initial output is in the execution transcript; durable executable cases are in the regression file.

**Implemented behavior**

The ration lookup and update share an ID-plus-cycle query, with missing/foreign records rejected before derived-data reads or effects. The successful edit response serializes the schema to a dictionary. Every insight dispatcher call requires the trusted server cycle; malformed, missing or mismatched model scope is denied before tool execution. The sole stream caller passes its controller-authorized cycle.

**Acceptance results**

| Criterion | Result and evidence |
|---|---|
| Foreign/missing ration has no effects | PASS: real ownership traversal and in-memory MongoEngine collection snapshots preserve both cycles' feed, raw, result and forecast data; recompute callbacks not invoked |
| Legitimate edit retains behavior | PASS: feed/ration/leftover and raw FR updated; correct dictionary response; recomputation callback invoked |
| All registered insight tools enforce scope | PASS: all four tool names deny foreign/missing/malformed scope before invocation; actual owned growth reader returns owned ABW 10 while foreign fixture is 42 |
| Model/stream does not receive foreign results | PASS: stubbed model's foreign tool call produces denial, no foreign result enters subsequent model messages or SSE; foreign initial cycle rejected before model client |
| Independent review | PASS: VERIFY inspected production diff and independently ran focused suite; no material issues |
| Integrated backend regression suite | PASS: COS ran the complete backend suite on the changed source, 460 tests passing |

Commands, run from `core-be-teramina-main/`:

```text
.venv/bin/python -m pytest -q tests/test_feeding_insight_authorization.py tests/test_feeding.py
74 passed, 1 warning

.venv/bin/python -m pytest -q
460 passed, 29 warnings in 22.98s

git diff --check
passed
```

The 31 new regressions are backed by synthetic MongoEngine documents and real ownership helpers using mongomock. Signed-in identity and model clients are stubbed; numerical regeneration is mocked in the positive feeding test. Existing UUID/Pandas warnings remain. This evidence does not establish live HTTP/Firebase, production MongoDB, complete numerical recomputation or biological correctness. No production deployment occurred. Release/runtime verification is a separate gate owned by RELIABILITY/VERIFY when authorized.

**Learning LRN-01**

- Trigger: parent ownership checks coexisted with unconstrained child lookups and model-controlled tool scope; passing prior tests did not detect these paths.
- Root-cause hypothesis: ownership was checked at entry but not preserved through downstream identifiers. This is a source-grounded hypothesis about the defect, not a claim about an author's intent.
- Missed detector: negative two-owner service/controller cases and inspection of the actual model-tool dispatch boundary.
- Preventive change adopted: 31 durable regression cases, independently reviewed and executed, including denials, positive controls and model/SSE checks. This is a verified test-suite improvement; no untested prompt or authority change was promoted.
- Proposed broader process experiment: inventory parent/child and model-tool boundaries for the next security package, then have VERIFY select an unseen boundary to assess whether the checklist identifies its failure mode. This remains proposed until evaluated independently.
- Monitoring: VERIFY checks these protected cases with subsequent changes to either service or registry. Revalidate this record after relevant source changes; reopen on a guard failure. Revert only a defective implementation to its previous revision while retaining the regression and explicitly documenting that the vulnerable baseline is unsuitable for release.

**Mission handoff and next queue**

[MISSION-01](MISSION-01.md) prepares the daily pond/feed journey and field evidence requirements. Customer validation remains pending. Next technical package: AUTH-02/AUTH-03, coordinate refresh/session handling and token-purpose policy before edits. Other audit findings retain their original acceptance gates.
