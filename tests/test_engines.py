import unittest
from copy import deepcopy

from backend.engines.assessment import fingerprint, readiness, summarize
from backend.engines.integrity import integrity
from backend.services.analytics import operating_seconds, percent


class EvidenceRules(unittest.TestCase):
    def test_high_score_does_not_waive_blocker(self):
        data=dict(stage="recommended",complete=True,outcomes=True,proposal=False,revision_id=3,
                  interval=True,issues=[],pending=False,planned=True,active=True,
                  authorized_stage=True,capacity=True,objectives=True)
        result=readiness(data)
        self.assertGreater(result["score"],85)
        self.assertEqual(result["status"],"Blocked")
        self.assertIsNone(summarize([])["score"])
        data.update(stage="execution",reserved=False,approved=False,proposal=True)
        self.assertEqual(len(readiness(data)["blockers"]),2)

    def test_fingerprint_and_measurement(self):
        self.assertEqual(fingerprint({"a":2,"b":1}),fingerprint({"b":1,"a":2}))
        self.assertNotEqual(fingerprint({"a":2}),fingerprint({"a":3}))
        self.assertIsNone(percent(3,0))
        self.assertEqual(percent(0,5),0)
        self.assertEqual(operating_seconds(-19800,86400-19800,[8,18]),36000)
        self.assertEqual(operating_seconds(0,3600,[8,18]),0)

    def test_reconciliation_reused_missing_and_modified_receipt(self):
        source=dict(registrations=[dict(id=1,user_id=10,status="checked_in")],
                    scans=[dict(registration_id=1,kind="entry",duplicate=d) for d in [False,True]],
                    documents=[dict(id=1,actual="a",digest="a",status="approved",kind="generated"),
                               dict(id=2,actual="b",digest="b",status="approved",kind="receipt")],
                    expenses=[dict(id=5,receipt_id=2,status="approved",amount=50,uses=1,approver=3)],
                    budget=dict(approved=100,approver=3),feedback=[dict(user_id=10,rating=4)],
                    complaints=[],history=[dict(old_status=a,new_status=b,changed_by=3)
                       for a,b in [("recommended","approved"),("approved","ongoing"),("ongoing","completed")]],
                    revision_id=1,proposal_id=1,attachment_id=None,capacity=1,expected=1,
                    po_valid=True,booking_matches=True,completed_at="2026-01-01",actions=[1],codes=["PO1"])
        clean=integrity(source)
        self.assertEqual(clean["metrics"]["duplicates"],1)
        self.assertEqual(clean["metrics"]["verified"],1)
        self.assertFalse(clean["blockers"])
        for changes in [dict(uses=2),dict(receipt_id=99),dict(approver=None)]:
            changed=deepcopy(source)
            changed["expenses"][0].update(changes)
            self.assertEqual(integrity(changed)["severity"],"high")
        source["budget"]["approved"]=0
        source["documents"][1]["actual"]="changed"
        source["feedback"].append(dict(user_id=11,rating=1))
        result=integrity(source)
        self.assertGreaterEqual(len(result["blockers"]),4)
        self.assertEqual(result["metrics"]["response_percent"],100)
        self.assertEqual(result["metrics"]["remaining"],-50)
