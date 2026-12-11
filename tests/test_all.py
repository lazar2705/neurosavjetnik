import io, json, os, sys, tempfile, unittest, urllib.error
from datetime import datetime, timedelta
os.environ["NEURO_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ["NEURO_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import app as A  # noqa: E402
import drugs as D  # noqa: E402
import engine as E  # noqa: E402
import nlp  # noqa: E402

NOW = datetime(2026, 12, 1, 12)


def ep(**kw):
    base = {"when": NOW.isoformat(timespec="seconds"), "has_headache": True, "intensity": 5}
    base.update(kw)
    return base


def an(e, pf=None, hist=(), infos=None):
    return E.analyze(e, pf or {"age": 34}, list(hist), infos, resolve=D.resolve, classes_of=D.classes_of, now=NOW)


def ids(r):
    return [x["id"] for x in r["rules"]]


def day(n, **kw):
    return ep(when=(NOW - timedelta(days=n)).isoformat(timespec="seconds"), **kw)


MIG = dict(side="jedna", quality="pulsirajuca", intensity=7, duration_min=600, nausea=True, worse_activity=True)


class Engine(unittest.TestCase):
    def test_routine_when_no_flags(self):
        r = an(ep(side="obje", quality="pritiskajuca", intensity=3, duration_min=120))
        self.assertEqual(r["urgency"], "rutinski")
        self.assertIn("112", r["disclaimer"])

    def test_thunderclap_is_emergency(self):
        r = an(ep(thunderclap=True, intensity=10))
        self.assertEqual(r["urgency"], "hitno")
        self.assertIn("R1.1", ids(r))
        self.assertIn("112", " ".join(r["actions"]))

    def test_stroke_signs_facts_match_flags(self):
        r = an(ep(limb_weakness=True, speech_difficulty=True))
        rule = next(x for x in r["rules"] if x["id"] == "R1.2")
        self.assertEqual(r["urgency"], "hitno")
        self.assertEqual(len(rule["facts"]), 2)
        self.assertTrue(any("ruke" in f for f in rule["facts"]) and any("govor" in f for f in rule["facts"]))
        self.assertEqual(an(ep(aura="motorna"))["urgency"], "hitno")

    def test_meningitis_combination_and_neck_alone(self):
        self.assertEqual(an(ep(neck_stiff=True, fever=True))["urgency"], "hitno")
        self.assertEqual(an(ep(neck_stiff=True))["urgency"], "ubrzano")

    def test_head_injury(self):
        self.assertEqual(an(ep(head_injury=True, vomiting=True))["urgency"], "hitno")
        self.assertEqual(an(ep(head_injury=True))["urgency"], "ubrzano")

    def test_age_and_new_headache(self):
        self.assertEqual(an(ep(first_ever_or_new_type=True), pf={"age": 55})["urgency"], "ubrzano")
        self.assertEqual(an(ep(first_ever_or_new_type=True), pf={"age": 30})["urgency"], "rutinski")

    def test_vertigo_with_brainstem_signs(self):
        self.assertEqual(an(ep(has_headache=False, intensity=0, vertigo_type="napadi", double_vision=True))["urgency"], "hitno")
        self.assertEqual(an(ep(has_headache=False, intensity=0, vertigo_type="stalna", vertigo_minutes=2000))["urgency"], "ubrzano")
        self.assertEqual(an(ep(has_headache=False, intensity=0, vertigo_type="napadi", vertigo_minutes=30))["urgency"], "rutinski")

    def test_pregnancy_and_immunosuppression(self):
        self.assertEqual(an(ep(intensity=8), pf={"age": 30, "pregnant": True})["urgency"], "ubrzano")
        self.assertEqual(an(ep(first_ever_or_new_type=True), pf={"age": 30, "immuno_cancer": True})["urgency"], "ubrzano")

    def test_highest_urgency_wins(self):
        r = an(ep(thunderclap=True, progressive_weeks=True))
        self.assertEqual(r["urgency"], "hitno")
        self.assertGreaterEqual(len([x for x in r["rules"] if x["level"] == 1]), 2)

    def test_migraine_pattern_needs_five_attacks(self):
        r = an(ep(**MIG), hist=[day(i + 1, **MIG) for i in range(3)])
        self.assertIn("P2.1b", ids(r))
        self.assertNotIn("P2.1", ids(r))
        r = an(ep(**MIG), hist=[day(i + 1, **MIG) for i in range(4)])
        self.assertIn("P2.1", ids(r))
        self.assertEqual(r["urgency"], "rutinski")                 # obrazac sam po sebi nije hitan

    def test_migraine_criteria_boundaries(self):
        self.assertFalse(E.migraine_attack(ep(**{**MIG, "duration_min": 120})))          # kraće od 4 h
        self.assertFalse(E.migraine_attack(ep(**{**MIG, "nausea": False})))              # nema pratećih simptoma
        self.assertTrue(E.migraine_attack(ep(**{**MIG, "nausea": False, "photophobia": True, "phonophobia": True})))
        self.assertFalse(E.migraine_attack(ep(side="obje", quality="pritiskajuca", intensity=3, duration_min=600, nausea=True)))

    def test_aura_pattern(self):
        a = dict(MIG, aura="vizuelna", aura_minutes=25)
        r = an(ep(**a), hist=[day(1, **a)])
        self.assertIn("P2.2", ids(r))
        self.assertIn("P2.2b", ids(an(ep(**a))))

    def test_tth_and_cluster(self):
        t = dict(side="obje", quality="pritiskajuca", intensity=4, duration_min=240)
        self.assertIn("P2.3b", ids(an(ep(**t))))
        self.assertIn("P2.3", ids(an(ep(**t), hist=[day(i + 1, **t) for i in range(9)])))
        c = dict(side="jedna", intensity=9, duration_min=60, autonomic=True)
        r = an(ep(**c))
        self.assertIn("P2.4", ids(r))
        self.assertEqual(r["urgency"], "ubrzano")

    def test_vertigo_patterns(self):
        b = ep(has_headache=False, intensity=0, vertigo_type="kratki_polozaj")
        self.assertIn("P2.5", ids(an(b)))
        m = dict(has_headache=True, vertigo_type="napadi", vertigo_minutes=120, photophobia=True, intensity=4)
        self.assertIn("P2.6", ids(an(ep(**m), hist=[day(1, **m)])))
        me = dict(has_headache=False, intensity=0, vertigo_type="napadi", vertigo_minutes=90, tinnitus_fullness=True)
        self.assertIn("P2.7", ids(an(ep(**me), hist=[day(1, **me)])))

    def test_triggers_need_three_episodes_and_half(self):
        low = [day(i + 1, sleep_h=4.5) for i in range(3)]
        self.assertIn("T3.sleep", ids(an(None, hist=low)))
        mixed = [day(1, sleep_h=4), day(2, sleep_h=8), day(3, sleep_h=8)]
        self.assertNotIn("T3.sleep", ids(an(None, hist=mixed)))
        self.assertNotIn("T3.sleep", ids(an(None, hist=low[:2])))

    def test_medication_overuse_thresholds(self):
        simple = [day(i, meds_taken=[{"name": "Brufen"}]) for i in range(1, 16)]
        r = an(None, hist=simple)
        self.assertIn("T3.moh.simple_analgesic", ids(r))
        self.assertEqual(r["urgency"], "ubrzano")
        fewer = [day(i, meds_taken=[{"name": "Brufen"}]) for i in range(1, 14)]
        self.assertIn("T3.moh.simple_analgesic.near", ids(an(None, hist=fewer)))
        trip = [day(i, meds_taken=[{"name": "Imigran 50 mg"}]) for i in range(1, 11)]
        self.assertIn("T3.moh.triptan", ids(an(None, hist=trip)))
        old = [day(i + 40, meds_taken=[{"name": "Brufen"}]) for i in range(20)]
        self.assertFalse([i for i in ids(an(None, hist=old)) if "moh" in i])         # starije od 30 dana se ne računa

    def test_drug_timing_rule_uses_label_terms(self):
        info = {"name": "Topamax", "ingredients": ["topiramate"], "classes": [], "started_on": (NOW - timedelta(days=10)).date().isoformat(),
                "parts": [{"generic": "topiramate", "status": {}, "label": {"effective": "2024", "neuro": [{"term": "dizziness", "label_sr": "vrtoglavica", "sentences": ["x"]}]}, "faers": None}]}
        r = an(ep(), hist=[day(3)], infos=[info])
        self.assertTrue(any(i.startswith("T3.drug") for i in ids(r)))
        info["started_on"] = (NOW - timedelta(days=200)).date().isoformat()
        self.assertFalse(any(i.startswith("T3.drug") for i in ids(an(ep(), hist=[day(3)], infos=[info]))))


class Nlp(unittest.TestCase):
    def test_extract_and_negation(self):
        f = nlp.extract("Imam groznicu i ukočen vrat, ali nemam dvoslike.")["flags"]
        self.assertIn("fever", f)
        self.assertIn("neck_stiff", f)
        self.assertNotIn("double_vision", f)
        self.assertNotIn("neck_stiff", nlp.extract("nije ukočen vrat")["flags"])
        self.assertIn("speech_difficulty", nlp.extract("Otežan govor od jutros")["flags"])
        self.assertIn("neck_stiff", nlp.extract("UKOČENOST VRATA")["flags"])


class Drugs(unittest.TestCase):
    def test_resolve_and_classes(self):
        self.assertEqual(D.resolve("Brufen 400 mg")["ingredients"], ["ibuprofen"])
        self.assertEqual(D.resolve("Nurofen forte")["ingredients"], ["ibuprofen"])
        self.assertEqual(D.resolve("Nepoznatilijek")["ingredients"], ["nepoznatilijek"])
        self.assertIn("combination", D.classes_of(D.resolve("Panadol Extra")))
        self.assertEqual(D.classes_of(D.resolve("Imigran")), {"triptan"})

    def test_parse_label_extracts_neuro_sentences(self):
        r = D.parse_label({"effective_time": "20240101", "adverse_reactions": ["Headache and dizziness occurred. Rash was rare."], "warnings": ["Seizures have been reported."], "boxed_warning": ["x"]})
        terms = {t["term"] for t in r["neuro"]}
        self.assertTrue({"headache", "dizziness", "seizure"} <= terms)
        self.assertTrue(r["boxed"])

    def test_api_errors_are_reported_not_raised(self):
        def boom(url, timeout=2.5):
            raise urllib.error.URLError("nema mreže")
        old, D.http_get_json = D.http_get_json, boom
        try:
            r = D.lookup("Brufen", D.DictCache())
        finally:
            D.http_get_json = old
        st = r["parts"][0]["status"]
        self.assertTrue(all(v.startswith("greška") for v in st.values()))
        self.assertTrue(r["parts"][0]["partial"])

    def test_404_means_no_data(self):
        def nf(url, timeout=2.5):
            if "label.json" in url or "event.json" in url:
                raise urllib.error.HTTPError(url, 404, "nf", {}, None)
            return {"idGroup": {"name": "x"}}
        old, D.http_get_json = D.http_get_json, nf
        try:
            r = D.lookup("Metamizol", D.DictCache())
            self.assertEqual(r["parts"][0]["status"]["label"], "nema podataka")
        finally:
            D.http_get_json = old


def fake_api(url, timeout=2.5):
    if "rxcui.json?name=" in url:
        return {"idGroup": {"name": "x", "rxnormId": ["5640"]}}
    if "related.json" in url:
        return {"relatedGroup": {"conceptGroup": [{"tty": "IN", "conceptProperties": [{"rxcui": "5640", "name": "Ibuprofen"}]}]}}
    if "label.json" in url:
        return {"results": [{"effective_time": "20240101", "adverse_reactions": ["Headache and dizziness were reported."]}]}
    if "event.json" in url:
        return {"results": [{"term": "HEADACHE", "count": 900}, {"term": "NAUSEA", "count": 800}]}
    raise urllib.error.URLError("?")


class Api(unittest.TestCase):
    def setUp(self):
        self.c = A.app.test_client()
        A.LOGIN_FAILS.clear()
        self._old, D.http_get_json = D.http_get_json, fake_api

    def tearDown(self):
        D.http_get_json = self._old

    def user(self, name, **extra):
        r = self.c.post("/api/register", json={"username": name, "password": "Sigurna2026", "consent": True, "birth_year": 1990, "sex": "m", **extra})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        return {"Authorization": "Bearer " + r.get_json()["token"]}

    def analyze(self, h, **episode):
        r = self.c.post("/api/analyze", json={"episode": {"has_headache": True, "intensity": 5, **episode}}, headers=h)
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        return r.get_json()

    def test_registration_rules(self):
        self.assertEqual(self.c.post("/api/register", json={"username": "bezsaglasnosti", "password": "Sigurna2026", "birth_year": 1990, "sex": "m"}).status_code, 400)
        self.assertEqual(self.c.post("/api/register", json={"username": "ab", "password": "Sigurna2026", "consent": True, "birth_year": 1990, "sex": "m"}).status_code, 400)
        self.assertEqual(self.c.post("/api/register", json={"username": "slaba1", "password": "kratka1", "consent": True, "birth_year": 1990, "sex": "m"}).status_code, 400)
        self.user("reg_ok")
        self.assertEqual(self.c.post("/api/register", json={"username": "REG_OK", "password": "Sigurna2026", "consent": True, "birth_year": 1990, "sex": "m"}).status_code, 409)

    def test_registration_requires_and_saves_profile_data(self):
        base = {"password": "Sigurna2026", "consent": True}
        for bad in (None, "", "abc", 1800, 2999):
            r = self.c.post("/api/register", json={**base, "username": "godina_x", "birth_year": bad})
            self.assertEqual(r.status_code, 400, bad)
        r = self.c.post("/api/register", json={**base, "username": "sa_profilom", "birth_year": 1980, "sex": "z"})
        self.assertEqual(r.status_code, 200)
        p = self.c.get("/api/profile", headers={"Authorization": "Bearer " + r.get_json()["token"]}).get_json()
        self.assertEqual((p["birth_year"], p["sex"]), (1980, "z"))
        self.assertNotIn("migraine_history", p)
        self.assertEqual(p["age"], datetime.utcnow().year - 1980)

    def test_sex_only_male_or_female(self):
        base = {"password": "Sigurna2026", "consent": True, "birth_year": 1990}
        for bad in (None, "", "drugo", "x"):
            r = self.c.post("/api/register", json={**base, "username": "pol_x", "sex": bad})
            self.assertEqual(r.status_code, 400, bad)
        h = self.user("pol_ok", sex="m")
        self.assertEqual(self.c.put("/api/profile", json={"sex": "drugo"}, headers=h).status_code, 400)
        self.c.put("/api/profile", json={"pregnant": True}, headers=h)
        self.assertFalse(self.c.get("/api/profile", headers=h).get_json()["pregnant"])   # trudnoća samo za ženski pol

    def test_profile_autosave_partial_updates(self):
        h = self.user("autosave", sex="z")
        self.assertEqual(self.c.put("/api/profile", json={"pregnant": True}, headers=h).status_code, 200)   # šalje se samo promijenjeno polje
        p = self.c.get("/api/profile", headers=h).get_json()
        self.assertTrue(p["pregnant"])
        self.assertEqual((p["birth_year"], p["sex"]), (1990, "z"))                                          # ostalo je netaknuto
        self.assertEqual(self.c.put("/api/profile", json={"birth_year": 1500}, headers=h).status_code, 400)

    def test_lockout_and_token_invalidation(self):
        h = self.user("zakljucan")
        for _ in range(5):
            self.assertEqual(self.c.post("/api/login", json={"username": "zakljucan", "password": "x"}).status_code, 401)
        self.assertEqual(self.c.post("/api/login", json={"username": "zakljucan", "password": "Sigurna2026"}).status_code, 429)
        A.LOGIN_FAILS.clear()
        r = self.c.post("/api/password", json={"old": "Sigurna2026", "new": "Nova2026pass"}, headers=h)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.c.get("/api/profile", headers=h).status_code, 401)
        self.assertEqual(self.c.get("/api/profile", headers={"Authorization": "Bearer " + r.get_json()["token"]}).status_code, 200)

    def test_endpoints_need_login(self):
        for m, p in (("get", "/api/profile"), ("post", "/api/analyze"), ("get", "/api/episodes"), ("get", "/api/report"), ("get", "/api/export"), ("get", "/api/drug?name=x")):
            self.assertEqual(getattr(self.c, m)(p).status_code, 401, p)

    def test_analyze_saves_and_lists(self):
        h = self.user("dnevnik")
        res = self.analyze(h, thunderclap=True, intensity=10)
        self.assertEqual(res["analysis"]["urgency"], "hitno")
        self.assertIsNotNone(res["episode_id"])
        eps = self.c.get("/api/episodes", headers=h).get_json()
        self.assertEqual((len(eps), eps[0]["urgency"]), (1, "hitno"))
        r = self.c.post("/api/analyze", json={"episode": {"intensity": 4}, "save": False}, headers=h).get_json()
        self.assertIsNone(r["episode_id"])
        self.assertEqual(len(self.c.get("/api/episodes", headers=h).get_json()), 1)

    def test_medication_log_entry_without_headache(self):
        h = self.user("evidencija")
        ep = {"has_headache": False, "intensity": 0, "text": "Evidencija uzimanja lijeka", "meds_taken": [{"name": "Topamax"}]}
        self.assertEqual(self.c.post("/api/analyze", json={"episode": ep, "save": True}, headers=h).status_code, 200)
        rows = self.c.get("/api/episodes", headers=h).get_json()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["meds_taken"][0]["name"], "Topamax")
        self.assertFalse(rows[0]["has_headache"])

    def test_free_text_raises_urgency(self):
        h = self.user("tekst")
        res = self.analyze(h, text="Boli me glava, imam groznicu i ukočen vrat")
        self.assertEqual(res["analysis"]["urgency"], "hitno")
        self.assertTrue(any(t["flag"] == "neck_stiff" for t in res["analysis"]["extracted_terms"]))
        fact = next(r for r in res["analysis"]["rules"] if r["id"] == "R1.3")["facts"]
        self.assertTrue(any("prepoznato u opisu" in f for f in fact))
        self.assertEqual(self.analyze(h, text="Nemam groznicu ni ukočen vrat")["analysis"]["urgency"], "rutinski")

    def test_input_validation(self):
        h = self.user("validacija")
        self.assertEqual(self.c.post("/api/analyze", json={"episode": {"intensity": 11}}, headers=h).status_code, 400)
        self.assertEqual(self.c.post("/api/analyze", json={"episode": {"sleep_h": "abc"}}, headers=h).status_code, 400)
        self.assertEqual(self.c.post("/api/analyze", json={"episode": {"stress": 9}}, headers=h).status_code, 400)
        ok = self.c.post("/api/analyze", json={"episode": {"side": "<script>", "intensity": 3}, "save": False}, headers=h)
        self.assertEqual(ok.status_code, 200)

    def test_users_cannot_see_each_others_data(self):
        a, b = self.user("korisnik_a"), self.user("korisnik_b")
        eid = self.analyze(a, intensity=6)["episode_id"]
        self.assertEqual(self.c.get("/api/episodes", headers=b).get_json(), [])
        self.c.delete(f"/api/episodes/{eid}", headers=b)
        self.assertEqual(len(self.c.get("/api/episodes", headers=a).get_json()), 1)
        self.c.post("/api/meds", json={"name": "Brufen"}, headers=a)
        self.assertEqual(self.c.get("/api/meds", headers=b).get_json(), [])

    def test_profile_changes_rules(self):
        h = self.user("profil")
        self.assertEqual(self.c.put("/api/profile", json={"age": 130}, headers=h).status_code, 400)
        self.c.put("/api/profile", json={"age": 58, "sex": "z"}, headers=h)
        self.assertEqual(self.analyze(h, first_ever_or_new_type=True)["analysis"]["urgency"], "ubrzano")

    def test_drug_check_uses_apis_and_survives_outage(self):
        h = self.user("lijekovi")
        self.c.post("/api/meds", json={"name": "Brufen 400 mg", "started_on": (datetime.utcnow() - timedelta(days=5)).date().isoformat()}, headers=h)
        d = self.analyze(h, intensity=4)["analysis"]["drugs"]
        self.assertEqual(d[0]["ingredients"], ["ibuprofen"])
        self.assertTrue(any(t["term"] == "headache" for t in d[0]["label_neuro"]))
        self.assertTrue(any(t["term"] == "HEADACHE" for t in d[0]["faers_neuro"]))
        D.http_get_json = lambda url, timeout=2.5: (_ for _ in ()).throw(urllib.error.URLError("pad mreže"))
        h2 = self.user("lijekovi2")
        self.c.post("/api/meds", json={"name": "Topamax"}, headers=h2)
        r = self.c.post("/api/analyze", json={"episode": {"intensity": 4}, "save": False}, headers=h2)
        self.assertEqual(r.status_code, 200)                                   # pad API-ja ne ruši analizu
        self.assertEqual(r.get_json()["analysis"]["urgency"], "rutinski")
        self.assertTrue(any("greška" in str(v) for s in r.get_json()["analysis"]["drugs"][0]["status"] for v in s.values()))

    def test_meds_validation(self):
        h = self.user("lijek_val")
        self.assertEqual(self.c.post("/api/meds", json={"name": "a"}, headers=h).status_code, 400)
        self.assertEqual(self.c.post("/api/meds", json={"name": "Brufen", "started_on": "juče"}, headers=h).status_code, 400)

    def test_report_export_delete(self):
        h = self.user("izvjestaj")
        for _ in range(3):
            self.analyze(h, intensity=7, side="jedna", quality="pulsirajuca", duration_min=500, nausea=True, sleep_h=4, meds_taken=[{"name": "Brufen"}])
        rep = self.c.get("/api/report?days=90", headers=h).get_json()
        self.assertEqual((rep["episodes"], rep["headache_episodes"]), (3, 3))
        self.assertTrue(rep["questions"] and rep["disclaimer"])
        self.assertTrue(any(t["id"] == "T3.sleep" for t in rep["triggers"]))
        ex = self.c.get("/api/export", headers=h)
        self.assertEqual(len(json.loads(ex.get_data(as_text=True))["episodes"]), 3)
        self.assertEqual(self.c.delete("/api/account", json={"password": "pogresna"}, headers=h).status_code, 400)
        self.assertEqual(self.c.delete("/api/account", json={"password": "Sigurna2026"}, headers=h).status_code, 200)
        self.assertEqual(self.c.get("/api/episodes", headers=h).status_code, 401)

    def test_timing_demo_and_sources_status(self):
        h = self.user("demo_user")
        a = self.analyze(h, intensity=3)
        self.assertIsInstance(a["analysis"]["timing_ms"], int)
        self.assertEqual(self.c.post("/api/demo-episodes", headers=h).get_json()["added"], 6)
        self.assertEqual(len(self.c.get("/api/episodes", headers=h).get_json()), 7)
        d = self.c.get("/api/diary-analysis", headers=h).get_json()
        self.assertTrue(any(r["id"] == "P2.1" for r in d["rules"]))      # 6 jednostranih pulsirajućih napada -> obrazac migrene
        self.assertTrue(any(r["id"] == "T3.sleep" for r in d["rules"]))
        self.assertEqual(self.c.delete("/api/demo-episodes", headers=h).get_json()["deleted"], 6)
        self.assertEqual(len(self.c.get("/api/episodes", headers=h).get_json()), 1)
        st = self.c.get("/api/sources-status").get_json()
        self.assertEqual([x["name"] for x in st["sources"]][0], "RxNorm")
        self.assertTrue(all(x["status"] == "ok" for x in st["sources"]))   # fake_api odgovara na sve tri adrese

    def test_aliases_cover_common_neuro_drugs(self):
        for n, ing in (("Betaserc", "betahistine"), ("Sibelium", "flunarizine"), ("Inderal 40 mg", "propranolol"), ("Maxalt", "rizatriptan")):
            self.assertEqual(D.resolve(n)["ingredients"], [ing])

    def test_episode_detail_and_edit(self):
        h = self.user("izmjena")
        eid = self.analyze(h, intensity=4)["episode_id"]
        g = self.c.get(f"/api/episodes/{eid}", headers=h).get_json()
        self.assertEqual(g["data"]["intensity"], 4)
        r = self.c.put(f"/api/episodes/{eid}", json={"episode": {"intensity": 9, "thunderclap": True}}, headers=h)
        self.assertEqual(r.get_json()["analysis"]["urgency"], "hitno")
        self.assertEqual(r.get_json()["analysis"]["episodes_considered"], 1)        # sama epizoda se ne računa dvaput
        self.assertEqual(self.c.get("/api/episodes", headers=h).get_json()[0]["urgency"], "hitno")
        other = self.user("tudja_izmjena")
        self.assertEqual(self.c.get(f"/api/episodes/{eid}", headers=other).status_code, 404)
        self.assertEqual(self.c.put(f"/api/episodes/{eid}", json={"episode": {"intensity": 1}}, headers=other).status_code, 404)
        self.assertEqual(self.c.put(f"/api/episodes/{eid}", json={"episode": {"intensity": 99}}, headers=h).status_code, 400)

    def test_js_mime_type(self):
        r = self.c.get("/index.html")
        self.assertEqual(r.status_code, 200)

    def test_public_rules_page_and_health(self):
        r = self.c.get("/api/rules").get_json()
        self.assertEqual([l["level"] for l in r["levels"]], [1, 2, 3])
        self.assertIn("ichd3", r["sources"])
        self.assertTrue(self.c.get("/api/health").get_json()["ok"])
        self.assertEqual(self.c.get("/api/health").headers["Cache-Control"], "no-store")


if __name__ == "__main__":
    unittest.main()
