# Initial council work queue

**Research priorities, 2026-10-12**

The queue below preserves earlier implementation evidence. [The research strategy](../TERAMINA_RESEARCH_STRATEGY.md) supersedes its customer-discovery, pilot and hardware priorities. The active sequence is:

1. Define the owner's Excel/Google Sheets mapping, immutable snapshots and baseline research cases.
2. Complete EVAL-01 before using automated scores for promotion. Empty submissions, keyword-only answers and expectation overrides were reproduced as false passes on 2026-10-12.
3. Implement one persisted, reproducible research run with recorded tool evidence and resource limits.
4. Compare one narrow prompt/tool improvement on held-out tasks, then advance through the research strategy's modeling and recursive-improvement gates.

Existing integrity work remains relevant where it affects those research paths. External farmer adoption is not a dependency. The historical statuses below do not claim completion of this new sequence.

AUTH-01 and AUTH-04 are **locally verified**, with implementation, independent review and test evidence in [TRUST-01](work/TRUST-01.md). AUTH-02 and AUTH-03 are **locally verified** in [SESSION-01](work/SESSION-01.md), including token policy and release-transition gates. DATA-01 and DATA-02 are **locally verified** in [OBSERVATIONS-01](work/OBSERVATIONS-01.md), including historical ML features, source ownership and legacy-data/model compatibility limits. MISSION-01 has a [prepared discovery brief](work/MISSION-01.md); customer validation remains pending. Other items are **planned**. No production deployment is claimed. Recheck source state before implementation. Audit numbers below refer to [the September 27 technical review](../TERAMINA_TECHNICAL_REVIEW_2026-09-27.md).

**Mission and operating value**

MISSION-01 — PRODUCT leads; DOMAIN and ECON consulted; SCIENCE reviews evaluation design. Select one named customer/operator and one repeated decision, initially a candidate feed review or daily pond review. Document current workaround, available measurements, recording burden, resources, baseline economics and the minimum observation → decision → action → recheck journey. Existing repository evidence can prepare this; customer validation remains pending until real evidence exists. This discovery can accompany urgent reliability repairs.

**A — Identity and trust boundaries**

COS activates SECURITY, UX and VERIFY; AI/PLATFORM consultation is completed in earlier or later waves. Set the token contract before coordinating frontend/backend edits.

| ID / audit | Owner | Required acceptance evidence |
|---|---|---|
| AUTH-01 / #1 | SECURITY | Own cycle + foreign ration rejected before mutation; foreign record and relevant derived state unchanged even when later work would fail |
| AUTH-02 / #2 | UX | Actual Axios interceptor chain uses refresh credential, renews expired access and replays successfully; concurrent failure handling and logout behavior checked |
| AUTH-03 / #3 | SECURITY | Wrong-purpose tokens rejected; explicit rotation/revocation policy and existing-session transition tested |
| AUTH-04 / #11 | SECURITY, AI consulted | Foreign cycle requested by a stubbed model denied before data enters model/stream; every insight tool binds to authorized context |

VERIFY independently reviews all four. Include a separately scoped account-switch/private-cache regression if source inspection confirms the review's related concern. Prioritize AUTH-01 and AUTH-04 because they cross farm ownership boundaries.

**B — Trustworthy observations and consistent results**

SCIENCE/DOMAIN first agree on semantics. PLATFORM then owns overlapping ingestion files; AI or another assigned engineer can implement disjoint recommendation paths while VERIFY checks the integrated behavior. Audit #4 is deterministic decision logic even if its assigned implementer also holds the AI role.

| ID / audit | Owner | Required acceptance evidence |
|---|---|---|
| DATA-01 / #5 | PLATFORM, SCIENCE consulted | True observation time survives completion/imputation; copied values retain age and provenance; historical features cannot consume future samples |
| DATA-02 / #6 | PLATFORM, DOMAIN consulted | Explicit zero preserved or visibly rejected under field rules; blanks/deletions distinguished; raw feed, feed records and totals reconcile |
| DATA-03 / #7 | PLATFORM | Corrections/deletions refresh or visibly invalidate results/forecasts; Today, dashboard and P&L agree on source revision; retry and failure states tested |
| DATA-04 / #8 | PLATFORM, RELIABILITY consulted | UUID representation chosen after existing-storage inspection; actual BSON round trip and manual queue/log path work |
| ADVICE-01 / #4 | PLATFORM or assigned decision-logic implementer; DOMAIN/SCIENCE consulted | Dashboard and detail recommendation paths use the same dated-input contract; missing/stale evidence requests measurement; historical displays remain identified |

VERIFY reviews each boundary. DATA-01/02 semantics precede DATA-03 and final ADVICE-01 acceptance. DATA-04 can proceed independently where files permit. One named writer coordinates shared Sheets services; do not split edits there among concurrent agents.

Next package: DATA-03 source-revision consistency and derived-result refresh/invalidation, with DATA-04 BSON persistence where source ownership permits. DATA-01/02 closure covers new observation/source contracts; legacy provenance/ownership recovery requires reviewed source evidence, and old feeding model artifacts need retraining under the new feature contract. Retrospective model displays and legacy recommendation paths remain outside that closure.

**C — Reproducible release and scheduled work**

COS activates RELIABILITY, PLATFORM and VERIFY as needed. Preparation can begin earlier if capacity and files permit; release acceptance covers the integrated candidate.

| ID / audit | Owner | Required acceptance evidence |
|---|---|---|
| OPS-01 / #9 | RELIABILITY | Exact deployment configuration starts Beat with intended credentials and writable schedule storage; scheduled job is delivered and completes |
| OPS-02 / #10 | RELIABILITY | Frontend/backend/config tied to identified immutable release; environment changes serialized; failed release restores exact previous artifacts and configuration |

VERIFY reviews runtime evidence; mocked configuration tests alone cannot close these integration gates.

**D — Evaluation and field usefulness**

| ID | Owner / reviewer | Deliverable and completion boundary |
|---|---|---|
| EVAL-01 | AI / VERIFY | Reproduce evaluator weaknesses described in LEARNING.md; enforce required-case manifest and independent expectations; add trace checks. No scientific-certification claim from keyword scores |
| ECON-01 | ECON + PLATFORM / independent reviewer | Reconcile potential-profit formulas and P&L definitions with worked partial-harvest examples; remove any confirmed double counting through scoped implementation |
| SCI-01 | SCIENCE / separate numerical reviewer | Inspect harvest uncertainty construction; compare declared uncertainty with held-out whole-cycle outcomes; label unsupported intervals and define calibration gate |
| PILOT-01 | PRODUCT / VERIFY plus qualified DOMAIN review where applicable | Named operator completes agreed journey; track burden, overrides, overdue checks, unknown responses, support effort and paid continuation; prospective design required for efficacy claims |

EVAL-01 precedes using that evaluator to promote model/prompt changes. SCI-01 and ECON-01 precede stronger financial/uncertainty claims. PILOT-01 can begin with discovery and shadow observation; affected active workflows require their technical and domain gates first.

COS should select the next work package by current consequence, dependency and evidence, not by maximizing concurrent activity. Database migration, native mobile, voice, graph visualization and other deferred scope remain subject to the existing architecture decision.
