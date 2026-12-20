"""Deterministic v1 scoring. A score is never an authorization decision."""
import hashlib
import json


def fingerprint(source):
    raw = json.dumps(source, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def check(name, weight, tests):
    known = [t for t in tests if t[0] is not None]
    failures = [t for t in tests if not t[0]]
    blockers = [action for ok, action, mandatory, ref in failures if mandatory]
    return dict(name=name, weight=weight, earned=round(weight*sum(bool(t[0]) for t in known)/len(tests), 2),
                status="fail" if blockers else "unknown" if len(known)<len(tests) else "warn" if failures else "pass",
                evidence=[t[3] for t in tests], blockers=blockers,
                explanation=f"{len(tests)-len(failures)} of {len(tests)} checks met",
                known=len(known), total=len(tests), actions=[t[1] for t in failures])


def summarize(checks):
    maximum = sum(c["weight"] for c in checks)
    score = round(100*sum(c["earned"] for c in checks)/maximum, 2) if maximum else None
    blockers = [action for c in checks for action in c["blockers"]]
    warnings = [a for c in checks for a in c["actions"] if a not in blockers]
    total = sum(c["total"] for c in checks)
    return dict(score=score, denominator=maximum, checks=checks, blockers=blockers, warnings=warnings,
                coverage=round(100*sum(c["known"] for c in checks)/total, 1) if total else None,
                recommendation=(blockers or warnings or ["No outstanding checks"])[0])


def readiness(s):
    execution = s["stage"] == "execution"
    docs = [(s["complete"], "Complete required proposal fields", True, "proposal"),
            (s["outcomes"], "Select at least one valid PO", True, "outcomes")]
    if s["stage"] != "preview":
        docs.append((s["proposal"], "Regenerate the current proposal and verify attachments", True,
                     f"Revision {s['revision_id']}"))
    venue = [(s["interval"], "Correct the schedule and choose a future start before approval", True, "interval"),
             (not s["issues"], "Resolve venue constraints: "+", ".join(s["issues"]), True, "availability"),
             (not s["pending"], "Review competing requests", False, "pending proposals")]
    budget = [(s["planned"], "Reconcile the proposed budget", True, "planned budget")]
    institution = [(s["active"], "Confirm an active committee appointment", True, "committee"),
                   (s["authorized_stage"], "Check approval history", True, "status history")]
    if execution:
        venue.append((s["reserved"], "Confirm a matching reservation", True, "reservation"))
        budget.append((s["approved"], "Confirm the approved budget", True, "budget approval"))
    planning = [(s["capacity"], "Check seat limit and registration mode", True, "registration"),
                (s["objectives"], "Describe the intended outcomes in more detail", False, "description")]
    result = summarize([check("Documentation",25,docs), check("Venue and scheduling",25,venue),
                        check("Budget",20,budget), check("Institution",15,institution),
                        check("Operations",15,planning)])
    score = result["score"]
    result["status"] = ("Blocked" if result["blockers"] else "Ready" if score >= 85 else
                        "Needs improvement" if score >= 60 else "Not ready")
    return result
