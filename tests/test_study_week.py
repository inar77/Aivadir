"""Public behavior and independent small-instance oracle for voluntary planning."""
from copy import deepcopy
from datetime import date, timedelta
from itertools import product
import random
import unittest

from fastapi.testclient import TestClient

from assessment_catalog import DUTIES
from catalog import BY_ID, SKILLS
from main import app
from study_week import StudyWeekRequest, study_week

URL = "/api/study-week"
BASE = date(2026, 12, 28)
ORDER = list(BY_ID)


def iso(day=0):
    return (BASE + timedelta(days=day)).isoformat()


def job(id, *, due=None, done=False, duty=False):
    return {"id": id, "done": done, "due": iso(due) if due is not None else None, "duty": duty}


def budget(n, minutes, onsite=False):
    return {"date": iso(n), "minutes": minutes, "onsite": onsite}


def placement(report):
    return {t["id"]: d["date"] for d in report["days"] for t in d["tasks"]}


def brute(jobs, days):
    """Enumerate assignments directly; no DP, no subset packing implementation."""
    days = sorted(days, key=lambda x:x["date"])
    jobs = sorted((j for j in jobs if not j["done"]),
                  key=lambda j:(j["due"] is None, j["due"] or "", ORDER.index(j["id"])))
    m = len(days)
    best = None
    best_point = None
    # m is a deliberately not-placed option, not an imaginary extra day.
    for coords in product(range(m + 1), repeat=len(jobs)):
        totals = [0] * m
        allowed = True
        for j, k in zip(jobs, coords):
            if k == m:
                continue
            t = BY_ID[j["id"]]
            d = days[k]
            if ((j["due"] is not None and d["date"] > j["due"]) or (t.onsite and not d["onsite"])):
                allowed = False
                break
            totals[k] += t.minutes
            if totals[k] > d["minutes"]:
                allowed = False
                break
        if allowed:
            point = (sum(x != m for x in coords), tuple(x != m for x in coords), tuple(-x for x in coords))
            if best_point is None or point > best_point:
                best = coords
                best_point = point
    return {j["id"]: days[k]["date"] for j, k in zip(jobs,best) if k != m}


class StudyWeekTests(unittest.TestCase):
    def setUp(self):
        self.api = TestClient(app)
        self.addCleanup(self.api.close)

    def plan(self, entries, days):
        r = self.api.post(URL, json={"entries":entries, "days":days})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn("set-cookie", r.headers)
        self.assertEqual(r.headers["cache-control"], "no-store")
        return r.json()

    def test_useful_packing_case_not_first_fit(self):
        r = self.plan([job("line",due=1),job("guide",due=1)], [budget(0,45),budget(1,30)])
        self.assertEqual(placement(r), {"guide":iso(0),"line":iso(1)})
        self.assertEqual(r["summary"],dict(selected=2,completed=0,scheduled=2,unscheduled=0,
                                          available_minutes=75,scheduled_minutes=75,free_minutes=0))
        self.assertEqual(r["conflicts"], [])
        self.assertEqual(r["version"],"study-week.v1")

    def test_earliest_deadline_then_catalog_tie_breaks_not_input_order(self):
        # Without a due date line comes first in catalog; earlier real due wins.
        days = [budget(0,30)]
        items = [job("line"),job("solar",due=0)]
        a = self.plan(items,days)
        self.assertEqual(placement(a), {"solar":iso(0)})
        self.assertEqual(self.plan(items[::-1], days),a)
        a = self.plan([job("solar",due=0),job("line",due=0)],days)
        self.assertEqual(placement(a), {"line":iso(0)})
        self.assertEqual(a["conflicts"][0]["reason"],"capacity_taken")

    def test_cardinality_precedes_earlier_due_date_and_is_explained(self):
        # We explicitly optimize how many complete exercises fit, not a severity,
        # job suitability score, urgency guarantee or total occupation of time.
        a = self.plan([job("guide",due=0),job("quality"),job("ev"),job("stock")],[budget(0,45)])
        self.assertEqual(set(placement(a)), {"quality","ev","stock"})
        c = a["conflicts"][0]
        self.assertEqual((c["id"],c["reason"],c["best_day"],c["extra_minutes"]),
                         ("guide","capacity_taken",iso(0),45))
        self.assertEqual(set(c["related_ids"]), {"quality","ev","stock"})

    def test_hard_due_dates_inclusive_no_late_placement(self):
        a = self.plan([job("quality",due=0),job("line",due=-1),job("guide",due=0)],
                      [budget(0,15),budget(1,120)])
        self.assertEqual(placement(a),{"quality":iso(0)})
        cs = {x["id"]:x for x in a["conflicts"]}
        self.assertEqual((cs["line"]["reason"],cs["line"]["best_day"],cs["line"]["extra_minutes"]),
                         ("before_window",None,None))
        self.assertEqual((cs["guide"]["reason"],cs["guide"]["best_day"]),("short_day",iso(0)))
        self.assertFalse(a["days"][1]["tasks"])
        self.assertEqual(a["summary"]["free_minutes"],120)

    def test_station_eligibility_checked_for_each_day_even_if_minutes_match(self):
        days=[budget(0,90,False),budget(1,45,True)]
        a=self.plan([job("bench"),job("brief",due=0)],days)
        self.assertEqual(placement(a),{"bench":iso(1)})
        self.assertEqual(a["conflicts"][0]["reason"], "onsite_unavailable")
        self.assertIsNone(a["conflicts"][0]["extra_minutes"])
        # Optional omitted onsite does not invent a physical work station.
        b=self.plan([job("bench")],[{"date":iso(),"minutes":45}])["conflicts"][0]
        self.assertEqual(b["reason"],"onsite_unavailable")
        self.assertNotIn("terminu",b["detail"])

    def test_indivisible_zero_and_multiple_short_days_are_not_a_session(self):
        a=self.plan([job("guide")],[budget(0,15),budget(1,30)])["conflicts"][0]
        self.assertEqual((a["reason"],a["best_day"],a["extra_minutes"]),
                         ("short_day",iso(1),15))
        self.assertEqual(a["related_ids"],[])
        b=self.plan([job("quality")],[budget(0,0),budget(1,0)])["conflicts"][0]
        self.assertEqual((b["reason"],b["best_day"],b["extra_minutes"]),("no_minutes",iso(),15))

    def test_completed_are_excluded_and_existing_task_names_and_counts_survive(self):
        e=[job("line",done=True,due=-1),job("quality",duty=True),job("stock")]
        a=self.plan(e,[budget(0,60)])
        names={t["id"]:t["title"] for t in a["days"][0]["tasks"]}
        self.assertEqual(names,{"quality":DUTIES["quality"][0],"stock":BY_ID["stock"].title})
        self.assertEqual(a["completed_ids"],["line"])
        self.assertEqual(a["summary"]["selected"],3)
        self.assertEqual(a["summary"]["completed"],1)
        self.assertEqual(a["summary"]["scheduled_minutes"],30)
        self.assertEqual(a["summary"]["free_minutes"],30)
        self.assertEqual(a["conflicts"],[])

    def test_empty_and_all_done_do_not_create_sample_data(self):
        for entries in [[],[job("line",done=True)]]:
            a=self.plan(entries,[budget(2,30)])
            self.assertEqual(a["summary"]["scheduled"],0)
            self.assertEqual(a["summary"]["free_minutes"],30)
            self.assertEqual(a["conflicts"],[])
            self.assertFalse(a["days"][0]["tasks"])

    def test_discontinuous_dates_calendar_edges_and_limits(self):
        a=self.plan([job("quality")],[budget(6,15),budget(0,0)])
        self.assertEqual([x["date"] for x in a["days"]],[iso(),iso(6)])
        self.assertEqual(placement(a),{"quality":iso(6)})
        b=self.plan([dict(id="quality",done=False,due="2024-02-29")],
                    [dict(date="2024-02-29",minutes=15)])
        self.assertEqual(placement(b),{"quality":"2024-02-29"})
        maxima=self.plan([job(k) for k in BY_ID],[budget(i,480,True) for i in range(7)])
        self.assertEqual(maxima["summary"]["scheduled"],len(BY_ID))
        self.assertEqual(set(placement(maxima)),set(BY_ID))
        self.assertEqual(maxima["summary"]["scheduled_minutes"],sum(x.minutes for x in BY_ID.values()))

    def test_conflict_details_explain_actual_remaining_space_not_invented_sessions(self):
        a=self.plan([job("line"),job("solar"),job("guide")],[budget(0,40),budget(1,35)])
        days={d["date"]:d for d in a["days"]}
        for c in a["conflicts"]:
            d=days[c["best_day"]]
            self.assertEqual(c["extra_minutes"],c["minutes"]-d["free_minutes"])
            self.assertEqual(set(c["related_ids"]),{j["id"] for j in d["tasks"]})

    def test_determinism_readonly_and_new_call_unchanged(self):
        payload={"entries":[job("quality"),job("line",due=0),job("brief")],
                 "days":[budget(1,15,True),budget(0,30,False)]}
        req=StudyWeekRequest.model_validate(payload)
        original=deepcopy(req.model_dump())
        a=study_week(req).model_dump()
        self.assertEqual(req.model_dump(),original)
        self.assertEqual(a,self.plan(payload["entries"][::-1],payload["days"][::-1]))
        self.assertEqual(a,self.plan(payload["entries"],payload["days"]))

    def test_integrates_identifiers_via_existing_public_catalog_and_plan_restore(self):
        catalog=self.api.get("/api/catalog").json()
        profile=dict(skills=dict.fromkeys(SKILLS),topics=[],goal="explore",sector="all",
                     style=[None]*3,minutes=30,onsite=False)
        plan={"version":1,"profile":profile,"entries":{"quality":{"done":False,"duty":True,"due":iso()}},
              "samples":{}}
        before=self.api.post("/api/plan/restore",json=plan).json()
        sched=self.plan([dict(id=id,**entry) for id,entry in before["entries"].items()],[budget(0,30)])
        t=sched["days"][0]["tasks"][0]
        self.assertEqual((t["minutes"],t["title"]), (catalog["tasks"][t["id"]]["minutes"],
                                                     catalog["tasks"][t["id"]]["duty"]))
        self.assertEqual(self.api.post("/api/plan/restore",json=plan).json(),before)
        self.assertEqual(self.api.post("/api/plan/summary?today="+iso(),json=plan).json()["completed"],0)

    def test_oracle_and_conservation_on_random_small_instances(self):
        rng=random.Random(4407)
        for example in range(240):
            n=rng.randrange(1,6)
            m=rng.randrange(1,4)
            js=[job(k,due=rng.choice([None,-1,0,1,2,4]),done=rng.random()<.1) for k in rng.sample(ORDER,n)]
            ds=[budget(d,rng.choice([0,5,14,15,30,35,45,60,90]),rng.choice([True,False])) for d in range(m)]
            result=study_week(StudyWeekRequest.model_validate({"entries":js,"days":ds})).model_dump()
            with self.subTest(case=example):
                self.assertEqual(placement(result),brute(js,ds))
                orig={e["id"] for e in js}
                planned=[t["id"] for d in result["days"] for t in d["tasks"]]
                conflicts=[t["id"] for t in result["conflicts"]]
                all_ids=planned+conflicts+result["completed_ids"]
                self.assertEqual(set(all_ids),orig)
                self.assertEqual(len(all_ids),len(set(all_ids)))
                for d in result["days"]:
                    self.assertLessEqual(d["used_minutes"],d["minutes"])
                    self.assertEqual(d["free_minutes"],d["minutes"]-sum(t["minutes"] for t in d["tasks"]))
                self.assertEqual(result["summary"]["scheduled_minutes"]+result["summary"]["free_minutes"],
                                 result["summary"]["available_minutes"])

    def test_rejects_bad_dates_duplicate_unknown_and_far_apart_entries_without_echo(self):
        good_job=job("quality"); good_day=budget(0,30)
        bad=[
            {"entries":[good_job,good_job],"days":[good_day]},
            {"entries":[dict(good_job,id="private-example")],"days":[good_day]},
            {"entries":[dict(good_job,note="private-example")],"days":[good_day]},
            {"entries":[dict(good_job,done=1)],"days":[good_day]},
            {"entries":[dict(good_job,duty=1)],"days":[good_day]},
            {"entries":[dict(id="line",due=iso())],"days":[good_day]},
            {"entries":[],"days":[good_day,good_day]},
            {"entries":[],"days":[good_day,budget(7,15)]},
            {"entries":[],"days":[]}, {"entries":[], "days":[budget(i,15) for i in range(8)]},
            {"entries":[good_job]*9,"days":[good_day]},
            {"entries":[],"days":[dict(good_day,onsite=0)]},
            {"entries":[],"days":[dict(good_day,private_name="private-example")]},
            {"entries":[],"days":[good_day],"profile":{"id":"private-example"}},
        ]
        for when in ["2026-02-29","2026-13-01","2026-12-00","0000-01-01","2026-12-28T00:00:00Z",
                     "20261228"," 2026-12-28","2026-1-2",0,True]:
            bad.extend([{"entries":[],"days":[dict(good_day,date=when)]},
                        {"entries":[dict(good_job,due=when)],"days":[good_day]}])
        for arg in [True,-1,481,22.0,"30",None]:
            bad.append({"entries":[],"days":[dict(good_day,minutes=arg)]})
        for i, body in enumerate(bad):
            with self.subTest(case=i):
                r=self.api.post(URL,json=body)
                self.assertEqual(r.status_code,422,r.text)
                self.assertEqual(r.headers["cache-control"],"no-store")
                self.assertEqual(r.json(), {"detail":[{"loc":["body"],"type":"validation_error",
                                                       "msg":"Nieprawidłowe dane wejściowe."}]})

    def test_rejects_oversize_payload_and_does_not_store_state(self):
        r=self.api.post(URL,json={"entries":[],"days":[budget(0,30)],"note":"x"*530000})
        self.assertEqual(r.status_code,413)
        self.plan([job("bench")],[budget(0,60,True)])
        with TestClient(app) as new:
            r=new.post(URL,json={"entries":[],"days":[budget(1,0)]})
            self.assertEqual(r.json()["summary"]["selected"],0)
            self.assertNotIn("set-cookie",r.headers)


if __name__ == "__main__":
    unittest.main()
