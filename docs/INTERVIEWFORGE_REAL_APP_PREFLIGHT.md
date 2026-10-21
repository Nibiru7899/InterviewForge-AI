# Real application launch — read-only preflight

14 October 2026. No real database migration, repair, provider call or application startup was performed during this preflight.

## Actual configured database

- Root `.env` selects `C:/Users/SAI KRISHNA/OneDrive/Documents/EndSemester/interviewforge.db` using an absolute SQLite location. No database-URL override was present in the current process, Windows user environment or Windows machine environment.
- Resolving configuration from the repository root or `backend` selects the same file. No configuration edit is needed to stabilize the current location. The application default is relative, but it is overridden by the existing `.env`.
- This populated database is at `0009_phase3_targeting`. It contains 5 users, 9 resumes, 8 confirmed-version records, 20 projects, 15 sessions, 6 reports, 76 turns and 133 agent-call records. The version mismatch is missing migrations, not the empty `backend/interviewforge.db` being selected.
- The empty `backend/interviewforge.db` has no schema. The two checkpoint databases are not the configured target: one is empty, the other has one user and no sessions/reports. Older `interviewforge.pre-*` files contain older revisions and fewer records; none should replace the current database.
- SQLite quick integrity check passed. Two foreign-key violations remain, described below.
- The encryption key comes from the existing root `.env`. All 257 populated encrypted fields authenticated/decrypted with it; none failed. No decrypted values or key material were printed or persisted by the diagnostic.
- A provider API key is configured, and all five configured model IDs are free variants. Provider availability and actual inference were not tested. No fake provider was installed into the real application.

## Migration prerequisites and blocker

Required path: `0009 → 0010_resume_measurement → 0011_evidence_contradictions → 0012_integrity_signals_consent → 0013_session_project_snapshot`.

Read-only checks found no duplicate consent records, no NULLs in currently existing columns made required by 0012, no invalid follow-up-signal JSON objects, and no selected-project ownership/version mismatch or unconfirmed selected project. Tables introduced by later migrations are absent as expected, not assumed already validated.

**Blocker:** exactly two `agent_calls.resume_version_id` values reference missing `resume_versions` rows. These missing versions were not found in any of the three existing pre-0007/pre-0008/pre-0009 backups inspected. The reference column permits NULL. Migration 0012 will deliberately refuse these orphans; validation must not be disabled or skipped.

Proposed repair, requiring explicit approval: set only those two dangling references to NULL, preserving both agent-call rows and all their remaining metadata. The verified pre-change backup retains the exact original values. Do not invent replacement resume versions or delete agent-call records. If the owner has another authoritative backup containing the missing versions, approved recovery from it is an alternative to clearing references.

## Approval-gated backup and migration procedure

1. Confirm the above file is the intended database; stop all writers before changes. It is inside OneDrive, so concurrent access/synchronization during maintenance must be avoided.
2. Create a uniquely named, Git-ignored pre-change `.db` backup using SQLite's backup API from a read-only source connection, not an uncoordinated copy of just the main file. Keep the existing encryption key and signing configuration secure and unchanged. Do not print or commit the configuration.
3. Open the backup read-only; compare table counts, primary-key sets, schema revision and integrity results. Verify the same key decrypts its existing encrypted fields. Record a manifest containing counts/hashes only, never candidate content or credentials.
4. After approval, transactionally repair precisely the two orphan references. Abort if their count or identity changed. Check all foreign keys again; any additional violation requires a new decision, not automatic reconciliation.
5. Apply the existing online forward migration path through 0013 with the original key. These migrations encrypt existing report facts and turn signals, enforce constraints and freeze confirmed project context; they do modify persistence representation. SQLite batch operations can rebuild tables, require free space and need exclusive maintenance. 0012/0013 are forward-only.
6. Verify all pre-existing users/resumes/projects/sessions/reports/turns are preserved by counts and identity sets; compare report/answer facts in memory using content digests, not displayed text. Recheck encryption, ownership, constraints, migration head and unchanged credentials. The only approved metadata repair is the two cleared invalid references.
7. Start the real backend on loopback port 8001 and frontend on loopback port 5173 with the current `.env` and normal provider factory. Do not use the isolated-test scripts. Startup may recover expired operational records; this is normal real-runtime bookkeeping, not a read-only check.
8. Verify health/readiness and non-mutating UI navigation. The owner signs in with an existing account. New confirmations, sessions, answer submissions or account deletion require separate approval; never use real candidate records for destructive tests. Hosted execution requires existing consent and free configured endpoints; do not claim model execution from startup alone.

Recovery: keep writers stopped. Preserve the failed database and any journal/WAL sidecars for investigation. Restore the verified pre-change snapshot using a controlled SQLite backup/restore procedure with the original configuration/key, then verify the restored 0009 revision, original counts, identities and decryptability before any compatible runtime accesses it. Do not attempt Alembic downgrade, discard a journal blindly, or run the new 0013-dependent runtime against restored 0009. Recovery procedures operate only with explicit approval; none have run here.

## Decision required

Approve a verified backup, the narrowly scoped two-reference repair, forward migration through 0013, preservation verification and launch of the real application. Without approval, leave the database and existing records unchanged. If clearing those two references is not acceptable, supply another authoritative backup for targeted recovery instead.

Read-only diagnostic: `scripts/runtime_preflight.py`. It uses SQLite `mode=ro` plus `query_only`, prints non-sensitive aggregate checks and never imports the application startup hooks.
