"""Completed-event reconciliation. Findings are prompts for human review."""
from collections import Counter
from .assessment import check, summarize


def reconcile(registrations, scans):
    people = {r["id"]: r["user_id"] for r in registrations if r["status"]=="checked_in"}
    entries = Counter(c["registration_id"] for c in scans if not c["duplicate"] and c["kind"]=="entry")
    verified = {uid for rid,uid in people.items() if entries[rid]}
    return verified, sorted(set(people)^set(entries)), sum(n-1 for n in entries.values())


def integrity(s):
    verified, mismatches, repeated = reconcile(s["registrations"],s["scans"])
    duplicates = sum(c["duplicate"] for c in s["scans"])
    docs = {d["id"]:d for d in s["documents"]}
    costs = s["expenses"]
    totals = {key:sum(x["amount"] for x in costs if x["status"]==key)
              for key in ("approved","pending","rejected")}
    budget = s["budget"]
    limit = budget.get("approved")
    bad_receipts = []
    for x in costs:
        d = docs.get(x["receipt_id"])
        if (not d or d["kind"]!="receipt" or d["actual"]!=d["digest"] or x["uses"]!=1 or
                (x["status"]=="approved" and (d["status"]!="approved" or not x["approver"]))):
            bad_receipts.append(x["id"])
    damaged = [d["id"] for d in docs.values() if d["actual"]!=d["digest"]]
    def approved(key):
        d = docs.get(key)
        return bool(d and d["status"]=="approved" and d["actual"]==d["digest"])
    responses = s["feedback"]
    valid = {f["user_id"]:f["rating"] for f in responses if f["user_id"] in verified and 1<=f["rating"]<=5}
    rate = round(100*len(valid)/len(verified),1) if verified else None
    unresolved = sum(c["status"]=="open" for c in s["complaints"])
    states = [h["new_status"] for h in s["history"]]
    linked = all(a["new_status"]==b["old_status"] for a,b in zip(s["history"],s["history"][1:]))
    checks = [
        check("Attendance",25,[
            (not mismatches and not repeated,"Reconcile scan and registration records",True,f"Unmatched registration IDs {mismatches}"),
            (len(verified)<=s["capacity"],"Review recorded attendance against capacity",True,"seat limit"),
            (True if verified else None,"Check for missing entry records",False,f"{len(verified)} distinct verified attendees")]),
        check("Finance",25,[
            (limit is not None and limit>=0 and bool(budget.get("approver")),"Locate budget authorization",True,"approved budget"),
            (totals["approved"]<=(limit or 0),"Reconcile spending above approval",True,"approved expenses"),
            (not bad_receipts,"Review unverified, foreign or reused receipts",True,f"Claim IDs {bad_receipts}"),
            (not totals["pending"],"Resolve pending expense claims",False,"pending claims")]),
        check("Documentation",20,[
            (approved(s["proposal_id"]) and (not s["attachment_id"] or approved(s["attachment_id"])),
             "Verify latest approved proposal and linked files",True,f"Revision {s['revision_id']}"),
            (s["po_valid"],"Check programme outcome mapping",True,"PO codes"),
            (not damaged,"Investigate changed document bytes",True,f"Changed document IDs {damaged}")]),
        check("Execution",10,[
            (s["booking_matches"],"Reconcile approved venue and occupancy with booking",True,"confirmed reservation"),
            ("ongoing" in states and "completed" in states and bool(s["completed_at"]),
             "Locate start and completion records",True,"execution transitions")]),
        check("Feedback",10,[
            (len(valid)==len(responses),"Reconcile attendee eligibility and duplicate feedback",True,"form responses"),
            (rate>=30 if valid else None,"Low or absent coverage. Gather more feedback before drawing conclusions",False,"response rate"),
            (not unresolved,"Follow up open complaints separately",False,"complaint register")]),
        check("Traceability",10,[
            (linked and all(h["changed_by"] for h in s["history"]) and "approved" in states,
             "Review gaps in approval history",True,"status sequence"),
            (True if s["actions"] else None,"Locate missing audit entries",False,"operational audit")])]
    result = summarize(checks)
    result.update(status="Findings" if result["blockers"] else "Incomplete" if result["warnings"] else "No discrepancies detected",
                  severity="high" if result["blockers"] else "advisory" if result["warnings"] else "none",
                  metrics=dict(verified=len(verified), expected=s["expected"], variance=len(verified)-s["expected"],
                               duplicates=duplicates, repeated_entries=repeated, approved_budget=limit,
                               remaining=limit-totals["approved"] if limit is not None else None, claims=totals,
                               eligible=len(verified), responses=len(responses), unique_valid=len(valid), response_percent=rate,
                               ratings={str(i):list(valid.values()).count(i) for i in range(1,6)},
                               open_complaints=unresolved, resolved_complaints=len(s["complaints"])-unresolved,
                               actual_duration=None, mapped_outcomes=s["codes"]))
    return result
