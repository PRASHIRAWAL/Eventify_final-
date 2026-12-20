# Eventify V4 baseline

Upstream HEAD, branch, remotes and dirty state unavailable. The .git pointer references missing D:/Eventify_latest. Local snapshot 0ae16f1 on upgrade/v4 is for isolated comparisons only. No AGENTS.md found.

FastAPI serves static dashboards and session routes. SQLModel uses SQLite with BEGIN IMMEDIATE. Committee proposals support date and epoch fields. Schema 6 skips trigger repair on existing databases. No maintenance table exists. Student, member, convenor and institute admin screenshots are a.png, member.png, chair.png and admin.png in .local-backup/v4 alongside openapi.json, source.zip and SQLite backup.db and restore.db. Both copies passed integrity_check. Keep these files private.

## Direct dependency metadata

Licenses are package metadata only. Transitive licenses, legacy assets, models, datasets and ownership need separate review.
- fastapi==0.121.3 MIT
- starlette==0.50.0 BSD-3-Clause
- uvicorn==0.40.0 BSD-3-Clause
- sqlmodel==0.0.24 MIT License
- SQLAlchemy==2.0.23 MIT
- pydantic==2.12.5 MIT
- httpx==0.28.1 BSD-3-Clause
- qrcode==8.2 BSD
- Pillow==12.0.0 MIT-CMU
- zxing-cpp==2.3.0 Apache License 2.0
- python-docx==1.2.0 MIT
- pypdf==6.12.0 BSD-3-Clause
- reportlab==4.4.10 BSD license (see license.txt for details), Copyright (c) 2000-2025, ReportLab Inc.

## Routes

- GET,HEAD /openapi.json openapi
- GET,HEAD /docs swagger_ui_html
- GET,HEAD /docs/oauth2-redirect swagger_ui_redirect
- GET,HEAD /redoc redoc_html
- POST /venues create_venue
- GET /dashboard dashboard
- POST /availability availability
- POST /venues/check quick_check
- POST /events create
- POST /events/{eid}/revise revise
- POST /events/{eid}/state change
- POST /events/{eid}/documents upload
- POST /events/{eid}/files upload_file
- GET /events/{eid}/documents/{did} download
- GET /events/{eid}/documents/{did}/preview preview
- POST /events/{eid}/expenses expense
- POST /events/{eid}/review/{kind}/{rid} review
- POST /events/{eid}/integrity integrity
- POST /events/{eid}/report report
- POST /appointments appoint
- POST /appointments/{tid}/end end_term
- POST /committees create
- POST /committees/{cid} update
- GET /committees/{cid}/members members
- POST /committees/{cid}/members/{tid} change_post
- POST /venues/{vid} update_venue
- POST /member/profile update_profile
- POST /member/venues venues
- POST /member/workforce workforce
- POST /member/success success
- POST /member/feedback feedback
- POST /events/{eid}/register register
- POST /events/{eid}/cancel cancel
- POST /events/{eid}/ticket ticket
- POST /events/{eid}/scan scan
- POST /events/{eid}/form publish
- POST /events/{eid}/feedback respond
- POST /events/{eid}/complaints complain
- POST /events/{eid}/complaints/{cid} resolve
- POST /events/{eid}/scan-photo scan_photo
- POST /events/{eid}/teams create_team
- POST /events/{eid}/teams/{tid}/invite invite
- POST /events/{eid}/teams/{tid}/join join
- POST /student/preferences set_preferences
- POST /events/{eid}/certificates release_certificates
- POST /events/{eid}/certificate-preview certificate_preview
- GET /events/{eid}/certificate download_certificate
- POST /events/{eid}/feedback-analysis feedback_analysis
- POST /events/{eid}/success-prediction predict
-  /fonts fonts
- GET /logo.png logo
- GET / home
- GET /login login_page
- GET /activate activation_page
- GET /dashboard/{session_key} dashboard_page
- GET /{name}.js script
- GET /style.css style
- GET /health health
- GET /ready ready
- POST /invite invite
- POST /activate activate
- POST /login login
- POST /session browser_login
- POST /logout logout

## Isolated baseline

Python 3.10 with requirements.txt and Playwright 1.56.0 in .venv. python -m unittest discover passed 26/26. python -m tests.browser and python -m tests.admin_browser both passed with Chrome.

## Post-audit recovery

The original worktree log confirmed branch v3 at 182e35cfe2f1d7e7828aff9213d0d0cc04266f6b. The current working copy is independent of the recycled parent. See [V4 progress](V4_PROGRESS.md) for recovery and integration evidence.
