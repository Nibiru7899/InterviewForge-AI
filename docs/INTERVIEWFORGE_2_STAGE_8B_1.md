# InterviewForge 2.0 — Stage 8B.1 release-blocking repairs

Completed locally on 20 October 2026. **Stage 8C readiness: NO-GO.** The clean-build blocker and durable admission implementation are repaired and verified offline. Real provider billing certification, independent assessment quality and production operational prerequisites remain release gates. No deployment or Stage 8C work occurred.

This batch used the existing dirty tree as its baseline. The user explicitly approved the pinned-wheel download and additive two-table migration after reviewing [the design](verification/stage8b1/BUDGET_DESIGN.md). That document remains the original proposal; this report describes the smaller final implementation. No normal candidate database, hosted generation, paid inference, models, commits, pushes, resets, new agents or external tracing were used. Package downloads were the separately approved exception to offline work.

| Gate | Result | Evidence and limits |
|---|---|---|
| Clean text and voice builds | VERIFIED locally | Two uncached, network-disabled builds per mode have identical image IDs and root layers; native voice imports, non-root readiness and synthetic journeys pass. Not cross-machine or cross-builder reproducibility. |
| Durable provider admission | VERIFIED with fake providers and PostgreSQL | 52 isolated PostgreSQL cases pass, including 34 new budget cases. Actual hosted usage/pricing is not certified. |
| Historical preservation | VERIFIED in scope | 413 protected files identical; deterministic benchmark JSON identical; migration and restore fixtures retain ciphertext/rows. No normal data inspected. |
| Production operations | PREREQUISITES OPEN | HTTPS/trusted edge, secret/key custody, durable encrypted backups, log retention and production sizing need operator evidence. |

## Clean build repair and provenance

The original offline failure was missing isolated build prerequisites (`setuptools>=75`), not a demonstrated application/dependency incompatibility. The preserved images lacked setuptools/wheel; their installed closures passed `pip check`. The repaired build explicitly supplies pinned bootstrap tools and builds the local project wheel with `--no-build-isolation --no-deps --no-index`. Runtime installation uses exact versions and SHA256 locks, binary wheels only, no network and no source dependency builds.

Changed source: [Dockerfile](../backend/Dockerfile), [text lock](../build/locks/stage8b1-text.txt), [voice lock](../build/locks/stage8b1-voice.txt), [tool lock](../build/locks/stage8b1-tools.txt), [.dockerignore](../.dockerignore), [.gitignore](../.gitignore). Voice remains the default. Text mode sets `INSTALL_VOICE=false` and disables ASR. The base is pinned by digest to the existing Linux amd64 Python 3.13 image, with compatible `av<17`. The application dependency ranges were not broadly changed; these release locks capture the verified closure, rather than claiming floating resolution is reproducible.

Approved download result: **83/83 exact wheels**, 175,869,625 retained artifact bytes, with recorded URLs, lengths and SHA256s in [download-results.json](verification/stage8b1/download-results.json). Interrupted partial transfers are not included in that retained-byte total; the interrupted/failed package transfers and resumes are preserved in the command ledger. The bounded transfers remained within the approved 512 MiB allowance. No model repository was fetched. Python TLS/handshake failures led to certificate-verified native curl for the same pinned artifacts, without version substitution. Missing wheels now use recorded URL/hash provenance when that manifest exists.

One command was stopped by the resource guard after sustained high **host** CPU (peak 99%, minimum available memory across guarded runs 6.15 GiB). This is not attributed to application load. Work resumed only after a healthy resource probe. A NumPy transfer timeout was resumed with a longer bounded transfer timeout for the same exact wheel. All failures remain visible.

Ordinary successful clean builds initially produced differing timestamp layers. The final command explicitly normalizes timestamps and disables provenance variability. The existing Docker driver required `unpack=false` with timestamp rewriting; the default-unpack exporter conflict was retained as failed evidence. This follows Docker's [image exporter options](https://docs.docker.com/build/exporters/image-registry/) and [reproducible timestamp guidance](https://docs.docker.com/build/exporters/oci-docker/). A new builder or Docker Desktop configuration change was unnecessary.

Actual successful command shape, executed separately for text/voice and `a`/`b` tags:

```powershell
docker --context desktop-linux build --pull=false --network=none --no-cache --provenance=false --platform linux/amd64 --build-arg SOURCE_DATE_EPOCH=1792454400 --build-arg INSTALL_VOICE=false --output type=image,push=false,unpack=false,rewrite-timestamp=true -f backend/Dockerfile -t interviewforge-stage8b1-text-repro-a .
```

The voice executions used `INSTALL_VOICE=true` and the corresponding voice tags. Verbatim argument arrays and exit codes are in [COMMANDS.md](verification/stage8b1/COMMANDS.md). Successful final build durations: text 16.015/18.015 seconds, voice 37.032/36.015 seconds. [Image/layer comparison](verification/stage8b1/build-reproducibility.json) contains exact IDs and configuration for all four tags. The text pair shares `sha256:25cb672d41e3a9eae10006eac468d3fa41efc9a23c0b6f12fd97625945749c09`. Both original Stage 8B images remained unchanged.

Images run as numeric UID/GID `10001:10001`, avoiding password-database mutation. Automatic approval review rejected an earlier proposed `/etc/shadow` backup command; it did not execute. The final Dockerfile removed account creation/password-database manipulation altogether. This is resolved through the numeric-user implementation, not a remaining approval request.

[Clean-image journeys](verification/stage8b1/clean-journeys.json) used stock final images, one API process, a private internal Docker network, read-only filesystem, dropped capabilities, no-new-privileges, 512 MiB/1 CPU and synthetic PostgreSQL. Each mode passed registration, consent, session start, two answers, duplicate-answer replay, finish, repeated report retrieval and learning-plan creation/retrieval. Each persisted exactly two answers and one report, with **zero actual hosted attempts**. Readiness was compatible at head 0020 and hosted admission blocked. Native voice libraries imported without constructing a model. Voice correctly reported `cache_missing`; text reported `disabled`. No real ASR inference or model download is claimed.

Reproduction needs the pinned base already present and the approved wheel cache at `build/stage8b1/wheels`. The cache is ignored by Git. [Download script](../scripts/download_stage8b1_wheels.py) verifies the recorded manifest and cache; invoking it when artifacts are absent performs package downloads, requiring the same explicit authorization boundary. A checkout without this prepared cache is intentionally not a network-resolving Docker build. Archive/cache custody and a new-machine build are future operator tasks. There were no parallel builds.

## Durable PostgreSQL admission and accounting

Source locations:

- [budget.py](../backend/app/agents/budget.py): explicit initialization, locked admission, dispatch fence, conservative settlement and startup recovery.
- [0020 migration](../migrations/versions/0020_inference_budgets.py), [models](../backend/app/infrastructure/models.py): `inference_budgets` and `inference_reservations`, checked nonnegative integer counters, unique attempt identity, owner/state index, user deletion `SET NULL`.
- [OpenRouter adapter](../backend/app/agents/openrouter.py), [owned adapter](../backend/app/agents/provider.py): admission for every physical HTTP attempt, body/message bounds, exact decimal reported-cost accounting and existing observed attempt journal.
- [profiles](../backend/app/application/profiles.py), [interviews](../backend/app/application/interviews.py), [reports](../backend/app/application/reports.py): stable owner/work identities at the existing five-role call sites.
- [privacy](../backend/app/application/privacy.py): own-only content-free budget export; account deletion removes attribution without refunding global liabilities.
- [config](../backend/app/config.py), [main](../backend/app/main.py), [Compose](../compose.yaml), [.env.example](../.env.example): fail-closed defaults, startup recovery and advisory capability reporting.

Existing AgentCall/AgentAttempt record **observed execution**, not spend permission. They are preserved separately from the new ledger; an uncertain request can retain a durable liability even if no success result is publishable. Tests verify actual fake transport counts and PostgreSQL rows, rather than interpreting a successful HTTP response as budget enforcement.

The final design uses one cumulative `application` budget row. Limits live in trusted configuration and its policy hash is persisted; reservations retain exact-model billing/consent snapshots. This is smaller than the proposal's general scope/epoch/limit columns. There is no scheduler, automatic reset, third candidate-balance table, general wallet API or new service. Initialization is explicit (`app.agents.budget.initialize()`); it is **never** performed by startup or migration and refuses an existing ledger. Positive request/token/candidate caps and certified exact-model policy are required. All defaults leave hosted processing disabled. This batch initialized only disposable fake-provider fixtures.

Admission locks the budget row `FOR UPDATE` in a short transaction. It validates authenticated ownership, current hosted consent and captured operation lease, then checks cumulative request/token/micro-USD allowance and global/candidate in-flight counts before committing a reservation. No transaction spans HTTP execution. Dispatch checks current consent revision/lease again and commits `reserved → dispatched` before the transport can send. Reusing an attempt identity cannot spend twice. HTTP/schema retries each require another reservation; existing deadlines and transport bounds remain.

Settlement is idempotent. Known valid usage settles with upward-rounded integer micro-USD; the larger of certified-rate charges and provider-reported cost is retained. Missing/partial usage holds the full reservation and concurrency slot. Model/billing-bound violations record additional representable debt and freeze future admission; unrepresentable liabilities freeze while retaining an unknown hold. Commit acknowledgement loss denies dispatch. Cancellation before dispatch may release token/money holds, but **never restores request allowance**. Cancellation/timeout after dispatch does not refund. A new API process cancels never-dispatched holds and converts dispatched work to unknown, retaining money, tokens and slots. Expired application leases cannot fence financial settlement.

The request body is limited to 65,536 serialized bytes and each message to 32,000 characters. These are transport bounds, not a tokenization proof. Real HTTP transports require PostgreSQL admission even in test/development; only an explicitly injected `httpx.MockTransport` in the test environment retains the old unmetered unit-test path. The new acceptance suite deliberately uses a different fake transport and exercises the real budget gate.

### What is guaranteed and what remains conditional

| Quantity | Enforcement | Assumptions/limits |
|---|---|---|
| Application admissions | Durable cumulative request cap, including retries and cancelled/unknown attempts | All hosted execution uses the gated existing adapter; config/database access is trusted. External account use is outside the application. |
| Candidate requests/concurrency | Durable per-user cumulative admissions and active holds | New-account/Sybil policy is outside this per-authenticated-account cap. Deletion anonymizes retained liabilities. |
| Token allowance | Reserve certified maximum billable input plus output/reasoning bound before HTTP | Provider/model ceilings must cover all billable usage; body characters do not establish that bound. Missing usage never creates allowance. |
| Monetary allowance | Reserve ceiling of certified token rates plus all fees; upward integer rounding | Exact-model pricing, fees, reasoning, provider routing and billing semantics must be independently certified. `:free` is not certification. |
| In-flight exposure | At most configured K global dispatched/unknown holds, K ≤ 8; candidate cap ≤ K | Application cancellation does not reverse provider receipt or charges. No unconditional provider-charge guarantee. |

With valid certified upper bounds, admitted spent-plus-reserved allowance cannot exceed the configured limits and concurrent requests cannot reuse the last unit. If a provider violates a bound, the first observed violation freezes admission; already dispatched requests can still charge. Excess is `sum(max(actual_i − reserved_i, 0))` across in-flight requests; if each excess has an independently valid bound `d`, it is at most `K*d`. Without such provider assumptions **there is no finite unconditional token/monetary charge bound**. Application budgets cannot control external account activity, retrospective billing changes or requests already received by the provider.

No real model billing policy was certified here and no hosted call was made. Empty/unverified policies refuse execution. Unknown liabilities can deliberately occupy all concurrency slots indefinitely; no speculative refund, automatic reconciliation, thaw or rollover was implemented. Reconciliation requires trusted provider evidence and a separately reviewed maintenance action. Configuration/policy changes fail closed against the stored hash rather than silently resetting consumption. These availability/custody limitations must be resolved operationally before hosted release, not hidden behind accounting metrics.

### PostgreSQL acceptance and preservation

[Budget tests](../scripts/stage8b1_pg/test_budget.py) plus existing runtime race/recovery journeys: **52 passed**, 31.09 seconds pytest / 35.031 seconds guarded execution. Coverage includes competing last-unit reservations, duplicate reserve/dispatch/settlement, all five roles, retry accounting, exhausted request/token/money limits with zero transport calls, candidate isolation, explicit cancellation, timeout/missing usage, owner deletion/export, consent revocation/re-enabling, SQL failure, lost reserve/dispatch commit acknowledgements, actual new-process recovery, exact decimal/submicro cost rounding and reported overrun debt. A full exhausted-budget API journey still finished through deterministic fallback without an extra provider call or duplicate answer/report.

Disposable online migration from historical fixtures through 0019 to **0020_inference_budgets** passed with no metadata difference and every prior table-row snapshot unchanged except the Alembic version. Historical encrypted report ciphertext stayed byte-identical; wrong-key decryption failed. Fresh disposable SQLite migration/metadata parity also passed; it is **not** used as concurrency acceptance. The expected historical 0012 offline command still exits 1 with `requires online preflight and encrypted backfill with the existing key`; successful online migration is reported separately.

[Restore evidence](verification/stage8b1/restore.json): a checksum-verified synthetic custom dump of 1,209,460 bytes was encrypted, decrypted and restored into a separately named disposable PostgreSQL target. All rows in 361 tables across nine coverage-selected schemas matched; wrong archive key rejected; restore/comparison 2.047 seconds. Selection covers reserved/dispatched/settled/cancelled/unknown/frozen/anonymized budget states, reports, resumes, projects, plans, cycles and turns. Repeated test DDL had filled the small source tmpfs; inspecting all retained schemas in one transaction also hit PostgreSQL's relation-lock limit. The harness used a bounded coverage subset and short per-schema transactions instead of increasing limits or dropping schemas. The existing empty public-schema archive entry was filtered after a failed first restore. All intermediate failures are retained. The source was retired only after backup/checksum/snapshots were saved.

This backup uses ephemeral **synthetic** key custody and is not proof of a durable production backup service, key recovery or production RTO/RPO. Plain synthetic dump artifacts contain no normal candidate information.

## Operational prerequisites and safe local findings

| Area | Verified locally | Required before release |
|---|---|---|
| HTTPS/proxy | Compose publishes frontend only on loopback; Nginx listens HTTP 8080; Uvicorn ignores proxy headers. Existing body/time/header protections unchanged. | Provision/verify public TLS and origin. Define the trusted proxy chain and strip untrusted forwarded headers at the edge. Inner Nginx currently sets scheme from its own HTTP hop; explicitly configure the approved TLS chain before trusting forwarded scheme/client IP. Do not enable blanket proxy trust. Verify redirects/security headers and certificate renewal. |
| Secrets/encryption | Production settings reject default/malformed encryption/signing settings and require explicit hosts/PostgreSQL credentials. No real secret values read or exported. Build context excludes nested env/private-key files. | Generate/store keys through approved secret custody, restrict Docker/host/env access, retain historical Fernet keys, document rotation and recovery. Environment values are visible to sufficiently privileged Docker operators. No rotation/provisioning performed. |
| Backups | Synthetic encrypted archive and separate-target restore above; immutable row/ciphertext comparison passes. | Configure durable encrypted backups, off-host access policy, retention/RPO/RTO, separately recoverable encryption keys and periodic restore drills. For an incident, preserve the source, verify backup hash/key offline, restore into an isolated new database, compare metadata/records, then explicitly approve any connection switch. No destructive downgrade or normal-volume restore tested. |
| Logs | Application allowlists operational fields; Nginx access log omits URL/body/identity. No external tracing enabled. | Configure Docker/host log rotation, restricted access and explicit retention/deletion. Compose currently has no logging driver rotation limits. Review Nginx error-log/request metadata too. Log volume or historical absence is not verified by source allowlisting. |
| Process/resources | One Uvicorn API worker; bounded operation workers 4/pending 16, transport workers 8, durable K ≤ 8, default DB pool 5+10. Serial guarded testing; no ASR/load benchmark added. | Size API, PostgreSQL, cache and one bounded ASR child separately; validate production workload/pool/soak/restart behavior before enlarging limits. Synthetic test-schema tmpfs exhaustion is not an application capacity measurement. No multiprocess readiness claim. |
| Provider outage/budget UX | Existing deterministic fallback completes synthetic API journeys, preserves duplicate-answer protection and produces one report. Live UI source/contracts unchanged. Capability reports configured state separately from budget admission. | Review provider policy/certification and operator unknown-liability reconciliation. Verify user-facing outage behavior under future authorized hosted testing. No live balances/private ledger shown to candidates. |

The restore container snapshot before cleanup used 136.9 MiB of its 512 MiB limit and 0.12% sampled CPU; this single observation is not a peak/soak measurement. No unrelated Docker services were restarted or Desktop settings changed. No normal database volumes were attached.

Cleanup status: automatic approval review initially rejected stopping/auto-removing the labelled tmpfs restore container under the user's no-destructive-operations restriction. The user then explicitly approved this specific cleanup. [Cleanup evidence](verification/stage8b1/cleanup.json) records successful retirement of only `interviewforge-stage8b1-restore` and an empty private verification network. No workaround was attempted. Final images and evidence remain preserved.

## Final verification and retained failures

The full suites ran once after substantive runtime changes. Later checks addressed Docker reproducibility and evidence harness corrections; no backend runtime source changed after that full suite. No unnecessary full-suite rerun was used.

| Fresh check | Result | Guarded seconds |
|---|---|---:|
| Backend pytest | 448 passed, two existing deprecation warnings | 220.141 |
| Disposable PostgreSQL acceptance | 52 passed | 35.031 |
| Frontend Vitest | 95 passed, 20 files | 55.047 |
| Ruff backend/tests/migrations | Passed | 1.016 |
| Format backend/tests/migrations | Passed | 1.016 |
| mypy | Passed, 95 source files | 1.000 |
| TypeScript | Passed | 1.015 |
| ESLint project command | Passed | 24.032 |
| Frontend production build | Passed | 26.031 |
| Contract regeneration | Passed, SHA unchanged | 4.000 |
| Deterministic evaluation runner | Passed; JSON matches Stage 8B exactly | 3.000 |
| Disposable SQLite migration/metadata | Passed at 0020 | 3.016 |
| Synthetic Compose modes/overrides | Passed | 3.016 |
| Clean-image journeys | Both modes passed | 29.031 |
| Encrypted PostgreSQL restore confirmation | Passed | 4.015 |
| Historical revision-0012 offline SQL | Expected exit 1; online checks separately pass | 2.000 |

[Actual command ledger](verification/stage8b1/COMMANDS.md) and each command's `command.json`/`output.log` include exact arguments, exit code, duration, native CPU/RAM samples and guard thresholds. Some harness-only commands failed before correction: old zero-argument fake-adapter compatibility, fixture datetime serialization, malformed raw JSON, too-short test idempotency key, answered-state assertion, Alembic-version snapshot exclusion, root-directory ESLint invocation, backup relation-lock/public-schema handling and Docker exporter/timestamps. Confirmations are separate entries; none are silently relabeled as passed. Root-directory ESLint was replaced by the declared `npm --prefix frontend run lint` command. Failed TLS/download/resource checks are also retained.

[Preservation manifest](verification/stage8b1/preservation.json) compares 516 baseline files: 413 protected files, including assessment math, authored evaluation fixtures/contracts, frontend source and Stage 8A/B evidence, remain identical. Existing runtime-file changes are limited to the Dockerfile, budget configuration/main/models, adapter integration and own-account privacy export. Current-status documentation, ignore rules, new migration/tests/tooling/locks/evidence and the current-head test assertion are recorded separately. Historical report/plan interpretation, scoring formulas, five-agent roles, prompts/rubrics and current UI are unchanged. Existing dirty work was not reset.

Installed skills were consulted selectively: Docker for pinned multi-stage offline builds/non-root execution; PostgreSQL for short locking transactions, integer types, constraints and isolated migration/recovery checks; FastAPI for existing dependency/ownership/fallback boundaries; security for secret/log/consent controls; observability for bounded content-free evidence. Rejected recommendations include new services, Redis/Kafka/gateways, broad architectural refactoring, new dependencies beyond approved build tools, speculative indexes, external telemetry and larger pools. Skill use is guidance, not readiness evidence. [Skill record](verification/stage8b1/SKILLS.md).

## Handoff and decision

The bounded Stage 8B.1 implementation is complete. Clean reproducibility and offline durable-admission mechanics have fresh evidence. **Do not deploy or begin Stage 8C.** Outstanding gates are independently validated assessment/evidence quality, certified provider billing ceilings and safely initialized production policy, trusted reconciliation/custody of unknown liabilities, HTTPS/proxy validation, secret/encryption-key recovery, durable encrypted backups, log rotation/access/retention and representative production recovery/resource evidence. Existing device/ASR/security-review limitations are not newly certified by this batch. See [completion handoff](verification/stage8b1/HANDOFF.md).
