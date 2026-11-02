# SESSION-01 — Session renewal and token purpose

2026-09-27 · Chief of Staff: parent agent · AUTH-02 and AUTH-03 · Local implementation and verification.

**Work brief**

- Problem: an operator should continue a pond review through ordinary access-token expiry; refresh credentials must not grant direct API access or let old credentials renew indefinitely after replacement.
- Outcome: correct refresh credential reaches the backend, purpose is enforced at every identity boundary, renewal rotates per-session credentials, and retry/failure handling does not revive or erase another session.
- Baseline: Axios overwrites the refresh Authorization header with stored access; JWTs lack a purpose claim and are accepted interchangeably; renewed refresh credentials do not invalidate previous ones.
- Scope: AUTH-02/03, necessary issuer/validator/endpoint changes, minimal MongoEngine refresh-session state, real Axios interceptor regressions, independent review and integrated checks.
- Authorization: user's instruction to proceed with the next council work; local reversible implementation. Production execution remains outside scope.
- Backend owner: SECURITY (`engineering_delivery`), authentication source, dedicated session helper/model and related backend tests.
- Frontend owner: UX (`mission_operations`), shared Axios client and related frontend tests. This agent holds the UX assignment in this session.
- Verifier: VERIFY (`evaluation_learning`), read-only independent review and decisive test execution.
- Chief owns this record and backlog updates. Writers preserve previous TRUST-01 changes and coordinate additional file scope.
- Acceptance: meaningful pre-fix reproductions; all issuers/identity validators enforce purpose; valid refresh rotates with old-token replay rejected; separate logins remain independent; malformed/expired/legacy/deleted-user requests deny safely; refresh endpoint returns generic401; actual Axios chain preserves refresh header, coordinates concurrent expiry, retries once, avoids recursive refresh and rejects failures; stale responses cannot overwrite/clear changed credentials; appropriate backend/frontend checks pass.
- Status: closed for requested local scope.
- Completion level: locally_verified.
- Budget: one bounded session package, two writers and one verifier; installed dependencies and synthetic local fixtures only. No paid model, production or external integration calls.

**Settled contract**

Use `token_type=access|refresh`, preserving 120-minute access and seven-day refresh lifetimes. Required claims and payload structure are validated. Ordinary API, returned-email and signed-in-user paths accept access only. The existing refresh route and `{token, refresh_token}` payload keys remain compatible.

Each Firebase login receives its own refresh session, with a random session ID and current refresh nonce hash. Renewal atomically matches that session/user/current nonce and unexpired state, then stores a new nonce hash and expiry. Only one renewal of a given credential wins; replay is denied without revoking the newer credential or another device. Explicit expiry enforcement is required even if TTL cleanup is delayed. Password login retains its access-only response with an explicit access purpose.

Invalid/expired/wrong-purpose/legacy/replayed refresh returns generic401. Refresh requests cannot recursively refresh themselves. The frontend uses one shared renewal for concurrent failures in the same runtime and checks captured session credentials before replacement, replay or failure cleanup. Authentication failure clears credentials and attempts Firebase sign-out; transient failures preserve credentials and reject the request.

**Compatibility and limits**

Untyped legacy JWTs fail closed; coordinated frontend/backend deployment requires one-time reauthentication. This package does not promise immediate revocation of already issued access tokens: they expire after 120 minutes, and local logout removes browser credentials. A server logout/revocation endpoint is outside scope. Refresh rotation rejects replay but does not claim prevention of theft of a still-current credential.

The client uses Web Locks, when available, to serialize same-origin renewal across tabs. A waiting tab can reuse a replacement only when its session and user identity are consistent; these parsed claims are a client continuity check, not an authorization decision. The server still verifies every token. Independent review added checks for mixed access/refresh keys during another tab's account transition. Without Web Locks, renewal remains single-flight within one runtime and competing tabs can require reauthentication. Deployment and real browser/Firebase/MongoDB verification remain later gates.

**Release preparation gate**

- Serve the updated frontend and ensure active clients reload before enabling strict backend purpose enforcement. Existing untyped credentials require reauthentication; do not deploy the strict backend alone to clients with the old recursive refresh behavior.
- The backend uses the new `refresh_session` MongoDB collection. Verify normal collection read/write and index-creation privileges, and the `expires_at` TTL index (`expireAfterSeconds=0`). Expiry is enforced in the atomic update independently of TTL cleanup.
- Exercise actual MongoDB concurrent rotation, two same-origin browser tabs, live Firebase login/expiry, transient failure and rollback using synthetic staging accounts when access is available. Local mocks do not close these gates.
- Strict rotation can consume a refresh token before its response reaches the browser. If that response is lost, retrying the old token is denied and reauthentication is required. No replay grace or server logout/revocation endpoint is claimed.
- Preserve a matched frontend/backend release and configuration for recovery. Returning to an old backend also returns its weaker purpose/rotation behavior, so rollback cannot be labeled a security remedy. Existing sessions minted by the new issuer should be assessed against the chosen rollback target.
- Broader private query-cache/account isolation is a separate concern from the late-renewal guards in this package.

**Evidence, learning and results**

Baseline commit: `6800b31263018984987a99dc599d87e3ad799d62`, preserving the preceding TRUST-01 changes. Application changes remain uncommitted. The [source identity manifest](SESSION-01-files.sha256) records SHA-256 for all thirteen files in this package; verify it from repository root using `shasum -a 256 -c council/work/SESSION-01-files.sha256`. Revalidate this evidence after source changes.

**Baseline reproductions**

SECURITY reproduced seven failing cases against the prior authentication behavior: ordinary auth accepted both typed refresh and untyped legacy tokens; refresh accepted typed access and untyped legacy tokens and issued credentials; empty, malformed Bearer and malformed Basic refresh requests returned400 rather than401. These are meaningful behavior checks, not new-helper import failures.

UX replaced the mocked Axios fixture with actual Axios interceptors and a local adapter. Before the fix, tests showed expired access overwriting the refresh Authorization header, missing-refresh errors resolving a redirect string, and network/500/503 renewal failures signing out instead of rejecting while preserving credentials.

After the first implementation, independent review identified competing-tab renewal as a consequence of strict rotation. The writer temporarily disabled Web Locks to reproduce two independent client instances using shared storage and a server accepting only one refresh: both original requests failed. Restoring coordination allows one renewal and both successful replays. That is simulated two-runtime evidence, not a native-browser result.

**Implemented source**

- Backend: `auth_bearer.py`, authentication controller, password/identity service and Firebase service use a shared typed-token helper. The new session model stores per-login refresh nonce hashes and expiry. Invalid refresh returns generic401.
- Frontend: shared Axios client preserves refresh headers, prevents recursive refresh, shares renewal, limits replay, handles temporary errors, protects changed credentials and coordinates through Web Locks when available. The ordinary Firebase sign-out callback also removes both credentials.
- Regressions: `tests/test_session_contract.py`, purpose-correct fixtures in `tests/test_auth_bearer.py`, real-pipeline `src/tests/helper/axios.test.ts`, and `src/tests/hooks/useFirebase.test.tsx` exercising the registered sign-out callback against real browser storage and user state.

**Acceptance results**

| Criterion | Result and evidence |
|---|---|
| Issuer and identity purpose boundaries | PASS: password/Firebase issuance, lifetime checks, API/email/user resolution, legacy and wrong-purpose denial |
| Rotation, replay and device isolation | PASS: one refresh winner, consumed nonce rejected, winning replacement and independent login remain renewable; hashed state and user/session binding checked |
| Expiry and malformed/deleted identity | PASS: actual issued refresh expiration, explicit expired-session predicate, missing claims, malformed IDs/session claims and deleted user deny safely |
| HTTP response contract | PASS: Ninja test-client protected route rejects refresh401; refresh endpoint denies invalid credentials401 and returns the existing token-pair keys on success |
| Actual client credential and retry behavior | PASS: real Axios interceptor/adapter pipeline sends refresh credential, shares concurrent/late renewal and retries each original request once |
| Failure and changed-session handling | PASS: rejected/hung/synchronous Firebase failures cannot prevent local cleanup; temporary/malformed-protocol failures preserve credentials; late logout/account changes cannot overwrite or clear changed pairs |
| Cross-runtime continuity | PASS locally with serialized mock Web Locks: one server renewal, matching replacement reused; mixed/changed account pairs and lock errors handled; validated snapshot retained during replay |
| Independent review | PASS: VERIFY independently ran backend52 and frontend33 targeted tests and inspected the token/client guards; Chief reviewed the final one-line sign-out cleanup and its regression, which the full226 run exercises |
| Integrated checks | PASS: backend491, frontend226, frontend lint/typecheck/build/bundle, source-identity and whitespace checks |

Commands and observed results:

```text
# From core-be-teramina-main/
.venv/bin/python -m pytest -q tests/test_session_contract.py tests/test_auth_bearer.py tests/test_firebase_auth.py
52 passed, 2 warnings

.venv/bin/python -m pytest -q
491 passed, 30 warnings in 22.38s

# From fe-teramina-main/
npm test -- src/tests/helper/axios.test.ts
33 passed

npm test -- src/tests/helper/axios.test.ts src/tests/hooks/useFirebase.test.tsx
34 passed

npm test -- --maxWorkers=2
37 files / 226 tests passed in 57.52s

npm run lint
passed

npm run typecheck
passed

npm run build
passed on final source, 37.05s

npm run bundle:check
78 JS files, 3,117,539 total bytes, 464,628 largest bytes; within budget

# From repository root
git diff --check
passed

shasum -a 256 -c council/work/SESSION-01-files.sha256
all13 entries match
```

The first unrestricted frontend run alongside the production build had four five-second timeouts in existing Today, Chat and Memory cases (221 passed). With build complete and two workers, all225 passed under unchanged assertions and timeouts; the previously failing cases completed in roughly1.3–1.7 seconds. After the final sign-out regression was added, all226 passed again with two workers. This supports execution-load sensitivity, not a claim that their original default parallel configuration is consistently reliable. No unrelated component source or test was changed. Backend warnings include existing MongoEngine/Pandas warnings and the Ninja tuple-response deprecation exercised by the new HTTP test. The build reports an outdated Browserslist dataset; dependency updates remain outside this package.

**Evidence limits**

Backend uses synthetic MongoEngine documents backed by mongomock, including a two-thread concurrency case. Ninja TestClient covers routing/authentication/serialization but not the entire deployed middleware/network stack. Firebase verification is stubbed. Frontend tests use actual Axios with adapters, two separately loaded client instances and simulated serialized Web Locks. Native browser locks, real MongoDB concurrency/index behavior and live Firebase remain release gates above. No production deployment or live farm session was exercised.

**Learning LRN-02**

- Trigger: passing mocked-interceptor tests did not expose the refresh header overwrite; untyped tokens allowed interchangeable purpose. Strict rotation then exposed a previously untested browser-tab interaction.
- Missed detectors: complete request interception, wrong-purpose/legacy negative cases, actual refresh lifecycle and two-context storage behavior.
- Preventive changes adopted:31 new backend cases,33 actual-Axios cases replacing the previous mocked test, a sign-out notification regression, and independently reviewed expiry/deletion fixtures that exercise the named property rather than failing early for wrong purpose.
- Final policy audit reproduced ordinary sign-out retaining the refresh token. A one-line callback cleanup now forgets both credentials; no query-cache refactor was included.
- Independent challenge strengthened the fixtures: cross-tab SID/user/purpose negatives use otherwise valid access claims; mixed original pairs are checked before continuity reuse; replay keeps its validated snapshot. Tests cannot pass merely because an unrelated fixture is malformed.
- Process observation: heavy concurrent build/test work on this host induced component timeouts. The successful rerun constrained workers and separated the build without changing tests. A general CI scheduling change remains a proposal until evaluated on its target runner.
- Monitoring: VERIFY retains these cases for auth/client changes. A guard failure reopens the item; role authority and domain policy were not modified. Future browser/staging cases should challenge the same invariants independently of the simulated lock implementation.

**Next queue**

AUTH-02 and AUTH-03 are locally complete. Next work package: DATA-01/02, preserve observation time/provenance through imputation and explicit zero through Sheets reconciliation. DATA-03 derived-state consistency and ADVICE-01 recommendation paths follow their source-contract dependencies. Customer validation in MISSION-01 remains pending.
