# Phase A integration on 20 December 2026

The missing parent repository was found in the Windows Recycle Bin. Its metadata confirms the original worktree was on v3 at 182e35cfe2f1d7e7828aff9213d0d0cc04266f6b. The recovered origin was https://github.com/tanishasharma1827/Eventify_latest.git. The tracked workspace contents matched that upstream commit after Git line-ending normalization. Both original indexes showed no staged differences.

The workspace now has an independent Git directory on upgrade/v4. The former pointer and original parent metadata are preserved in .local-backup/v4/original-git-pointer and .local-backup/v4/original-parent.git. The original verified patch and the isolated implementation remain intact. The patch has already been applied. No remote changes were made.

The [scheduling guide](doc/scheduling_v4.md) covers the four portals, operating limits, new APIs, migration and rollback. The workspace database stayed at version 6. Migration and testing used disposable files. The integrated migration passed a new synthetic V3 upgrade and repeat migration, with matching original table hashes, integrity check and no foreign key errors. Earlier versions use simulated fixtures.

The 33-test backend suite passed with zero failures and skips, including concurrent approvals, scope, overnight occupancy, slot ranking, maintenance and suggestion acceptance. EXPLAIN QUERY PLAN on isolated SQLite showed table scans for venue and committee event queries, audit history and model runs before indexing. Afterwards these queries used indexes and registration lookup used event and status together. These checks verify plan selection only.

Phases B through G and release and ownership review remain separate work. Do not publish private backup contents.

---

## Historical checkpoint before integration

The recovery and patch instructions below are retained for history and have been superseded.

﻿# V4 scheduling checkpoint

The original Git pointer requires D:/Eventify_latest/.git/worktrees/Eventify_v2_publish. Restore the matching parent repository and worktree metadata or provide a verified checkout before integration. Check git status, remotes and HEAD, then create a dedicated branch from the confirmed base. Run git apply --check V4-scheduling.patch before git apply V4-scheduling.patch. No upstream changes were made.

Local comparison branch upgrade/v4 under .local-backup/v4/work has snapshot 0ae16f1 and implementation e538e8e. The snapshot tracks the relevant source and tests only. Other pre-existing files are untracked in this copy. Keep .local-backup private. The code-only patch SHA256 is 30F6696D76F99102F24EF7F13E56F1AC6F9A132EA2B8C84F33EC094663E33E1C.

## Phase A progress

- backend/database.py upgrades supported schemas transactionally, checks integrity and foreign keys, rejects invalid or overlapping active intervals and installs half-open insert and update guards on reservations and blocks.
- backend/models.py adds event schedule mode, facilities storage, VenueBlock and ScheduleSuggestion.
- backend/committee.py records schedule mode in creation and revisions. Shared availability checks exclude maintenance and use stable ID ties. No new routes. Approved events stay locked. Use cancellation and a new proposal for rescheduling.
- tests/test_workflow.py exercises simulated versions 1 through 6, repeat upgrades, rollback, one-second collisions, adjacent intervals, maintenance privacy and competing approvals after migration.

## Verification and recovery

The baseline source archive, SQLite backup.db and restored restore.db are in .local-backup/v4. Both SQLite copies passed integrity checks. No live migration took place. Tests used temporary databases. A separate synthetic schema 6 generated with baseline code preserved row counts and hashes of old fields in all 26 tables after migration. OpenAPI matched the baseline. Historical versions 1 through 5 were simulated, with no archived production fixtures tested.

Run from the workspace root in PowerShell. Use a fresh disposable file for migration trials.

```powershell
$python = (Resolve-Path .venv\Scripts\python.exe).Path
Set-Location .local-backup\v4\work
$env:EVENTIFY_DB_URL = 'sqlite:///../trial.db'
& $python -m backend.migrate
& $python -m unittest discover
& $python -m tests.browser
& $python -m tests.admin_browser
```

For any future deployment, stop writes and take a fresh matching code and SQLite backup. To roll back, stop the server, preserve the failed database and sidecars, restore the matching code and database to a separate location, verify integrity and foreign keys and point the matching server at the restored file. Reconcile any later writes before reopening.

## Remaining work

Complete Phase A with facility validation, bounded IST slot search, maintenance permissions and audit, suggestion lifecycle, browser time inputs, calendar and proposal output. Verify student schedules, member drafting, convenor revisions and admin review end to end. Continue B through G including security, ownership review and release packaging. No release or filing material was generated.

Final isolated results were 29 passed, 0 failed, 0 skipped in unittest discovery and 2 passed browser workflows. Baseline was 26 passed and both browser workflows passed. Forward patch dry run passed.

Both integrated browser workflows passed, including the cross-timezone four-role flow, timed suggestions, maintenance creation and release and the day and week calendar views.

## Phase B

Implement stage-aware readiness and versioned snapshots. 34 backend tests and both Chrome workflows passed on isolated databases.

## Phase C

Reconcile completed-event evidence and retain independent decisions. 35 tests and both browser workflows passed after retries for clock discontinuities and correcting review navigation.

## Phase D

Add scoped institutional analytics and committee continuity. Schema 8 and 37 tests passed with both Chrome workflows including historical template copying and publication by a separately appointed convenor.

## Phase E

Harden sessions, file handling and audit trails with schema 9. All 38 tests and two Chrome workflows passed on Python 3.13 plus five compatibility tests on 3.10. The recommended runtime passed pip-audit. Python 3.10 remains limited by Pillow advisories.

## Phase F

Expand lifecycle, evidence and permission coverage. Fresh Python 3.13 install passed 43 tests and both Chrome workflows. Synthetic V3 to schema 9 migration preserved every prior field across 26 tables and passed repeated migration and integrity checks.
