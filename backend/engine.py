"""Ekspertski motor: IF-THEN pravila u tri nivoa sa objašnjenjem.
Nivo 1: znaci upozorenja (hitnost). Nivo 2: obrasci (probni, prema ICHD-3 i Bárány kriterijumima). Nivo 3: okidači, lijekovi i učestalost upotrebe lijekova.
Sistem ne postavlja dijagnozu i ne zamjenjuje ljekara; sva pravila su javna (vidi /api/rules) i treba da ih pregleda stručno lice."""
from datetime import datetime, timedelta

URG = {"rutinski": 0, "ubrzano": 1, "hitno": 2}
DISCLAIMER = ("Ovaj sistem je edukativna podrška za praćenje stanja i pripremu za pregled. Ne postavlja dijagnozu i ne zamjenjuje ljekara. "
              "Ako ste zabrinuti ili se stanje pogoršava, javite se ljekaru. U hitnim slučajevima pozovite 112 (ili hitnu pomoć).")
ACTIONS = {
    "hitno": ["Pozovite hitnu pomoć (112) odmah. Ne vozite sami.", "Ne čekajte da simptomi prođu i ne uzimajte dodatne lijekove bez savjeta ljekara.",
              "Recite ljekaru kada su simptomi počeli i koje lijekove uzimate."],
    "ubrzano": ["Javite se ljekaru što prije (u roku od 24 do 48 časova), a ranije ako se stanje pogorša.",
                "Ako se pojavi bilo koji znak sa crvenog spiska (npr. slabost, otežan govor, ukočen vrat sa temperaturom), pozovite 112.",
                "Ponesite izvještaj iz dnevnika i spisak lijekova."],
    "rutinski": ["Nastavite sa vođenjem dnevnika i zakažite redovan pregled ako se epizode ponavljaju.",
                 "Ako se pojavi bilo koji znak upozorenja ili se stanje promijeni, ponovo unesite epizodu i javite se ljekaru."],
}


def n(ep, key, default=None):
    v = ep.get(key)
    try:
        return float(v) if v not in (None, "") else default
    except (TypeError, ValueError):
        return default


def when(ep):
    try:
        return datetime.fromisoformat(str(ep.get("when"))[:19])
    except ValueError:
        return datetime.utcnow()


def vertigo(ep):
    return ep.get("vertigo_type") not in (None, "", "nema")


def txt(ep, flag):
    """Dodatak za objašnjenje kada je znak prepoznat u slobodnom tekstu."""
    p = (ep.get("_from_text") or {}).get(flag)
    return " (prepoznato u opisu)" if p else ""


def rule(rid, level, title, text, facts, sources, urgency=None):
    return {"id": rid, "level": level, "urgency": urgency, "title": title, "text": text, "facts": facts, "sources": sources}


# ---------- NIVO 1: znaci upozorenja ----------
def level1(ep, pf):
    out, hl = [], bool(ep.get("has_headache"))
    inten = n(ep, "intensity", 0)
    if ep.get("thunderclap"):
        out.append(rule("R1.1", 1, "Iznenadna, najjača glavobolja", "Glavobolja koja dostiže vrhunac za nekoliko sekundi do minuta može biti znak ozbiljnog stanja (npr. krvarenja u mozgu) i traži hitnu procjenu.",
                        ["Prijavljen nagli početak najjače glavobolje" + txt(ep, "thunderclap")], ["snnoop10"], "hitno"))
    stroke = [(k, t) for k, t in (("face_droop", "spuštanje ili iskrivljenost lica"), ("limb_weakness", "slabost ruke ili noge"), ("numbness_one_side", "utrnulost jedne strane tijela"),
                                  ("speech_difficulty", "otežan govor"), ("sudden_vision_loss", "iznenadni gubitak vida"), ("cant_walk", "iznenadna nemogućnost hodanja ili stajanja")) if ep.get(k)]
    if ep.get("aura") == "motorna":
        stroke.append((None, "slabost tokom aure"))
    if stroke:
        out.append(rule("R1.2", 1, "Znaci koji liče na moždani udar", "Iznenadna slabost, utrnulost, poremećaj govora ili vida mogu biti znaci moždanog udara; svaki minut je važan.",
                        [t + (txt(ep, k) if k else "") for k, t in stroke], ["stroke"], "hitno"))
    if ep.get("neck_stiff") and (ep.get("fever") or ep.get("confusion_faint")):
        out.append(rule("R1.3", 1, "Ukočen vrat uz temperaturu ili smetenost", "Ova kombinacija može ukazivati na infekciju ovojnica mozga (meningitis) i traži hitnu procjenu.",
                        ["Ukočen vrat" + txt(ep, "neck_stiff"), "Temperatura ili smetenost" + txt(ep, "fever")], ["snnoop10"], "hitno"))
    elif ep.get("neck_stiff") and hl:
        out.append(rule("R1.3b", 1, "Ukočen vrat uz glavobolju", "Ukočen vrat uz glavobolju treba da pregleda ljekar; uz temperaturu to je hitno.", ["Ukočen vrat" + txt(ep, "neck_stiff")], ["snnoop10"], "ubrzano"))
    if ep.get("head_injury") and (ep.get("vomiting") or ep.get("confusion_faint") or ep.get("seizure")):
        out.append(rule("R1.4", 1, "Povreda glave uz povraćanje, smetenost ili napad", "Nakon povrede glave ovi znaci traže hitan pregled.", ["Nedavna povreda glave" + txt(ep, "head_injury")], ["snnoop10"], "hitno"))
    elif ep.get("head_injury") and hl:
        out.append(rule("R1.4b", 1, "Glavobolja poslije povrede glave", "Nova glavobolja poslije povrede glave traži pregled.", ["Nedavna povreda glave"], ["snnoop10"], "ubrzano"))
    if ep.get("seizure") or ep.get("confusion_faint"):
        out.append(rule("R1.5", 1, "Epileptični napad, gubitak svijesti ili smetenost", "Ovi znaci traže hitnu procjenu.",
                        [("Epileptični napad" + txt(ep, "seizure")) if ep.get("seizure") else "Gubitak svijesti ili smetenost" + txt(ep, "confusion_faint")], ["snnoop10"], "hitno"))
    if vertigo(ep):
        brain = [t for k, t in (("double_vision", "dvoslike"), ("speech_difficulty", "otežan govor"), ("limb_weakness", "slabost ruke ili noge"),
                                ("numbness_one_side", "utrnulost"), ("cant_walk", "nemogućnost hodanja ili stajanja")) if ep.get(k)]
        if brain or (hl and inten >= 8 and ep.get("first_ever_or_new_type")):
            out.append(rule("R1.6", 1, "Vrtoglavica uz znake sa moždanog stabla ili malog mozga", "Vrtoglavica uz dvoslike, otežan govor, slabost ili nemogućnost hodanja može biti znak ugroženog moždanog krvotoka.",
                            ["Vrtoglavica: " + str(ep.get("vertigo_type"))] + brain, ["stroke", "barany"], "hitno"))
        if ep.get("vertigo_type") == "stalna" and n(ep, "vertigo_minutes", 0) >= 1440:
            out.append(rule("R1.7", 1, "Vrtoglavica duža od 24 časa", "Neprekidna vrtoglavica duža od dana traži pregled ljekara.", [f"Trajanje: {int(n(ep, 'vertigo_minutes'))} min"], ["barany"], "ubrzano"))
    if ep.get("hearing_sudden"):
        out.append(rule("R1.8", 1, "Iznenadni pad sluha", "Iznenadni gubitak sluha traži pregled ljekara u roku od jednog do tri dana (što prije, to bolje).", ["Prijavljen iznenadni pad sluha"], ["barany"], "ubrzano"))
    if ep.get("eye_pain_vision"):
        out.append(rule("R1.9", 1, "Bol u oku sa crvenilom i poremećajem vida", "Bolno crveno oko sa zamagljenim vidom ili oreolima oko svjetala može biti akutni glaukom i traži hitnu oftalmološku procjenu.", ["Bol u oku sa promjenom vida" + txt(ep, "eye_pain_vision")], ["snnoop10"], "hitno"))
    if hl:
        if (pf.get("age") or 0) >= 50 and ep.get("first_ever_or_new_type"):
            out.append(rule("R1.10", 1, "Nova vrsta glavobolje poslije 50. godine", "Nova glavobolja poslije 50. godine zahtijeva da ljekar isključi uzroke koji nisu primarni poremećaj glavobolje.", [f"Starost: {pf.get('age')}", "Nova ili prvi put u životu"], ["snnoop10"], "ubrzano"))
        if ep.get("progressive_weeks") or ep.get("worse_cough_posture"):
            out.append(rule("R1.11", 1, "Progresivna glavobolja ili vezana za kašalj, naprezanje ili položaj", "Pogoršanje tokom sedmica ili glavobolja koja se pojačava kašljem, naprezanjem ili promjenom položaja traži pregled.",
                            [x for x, k in (("Pogoršava se tokom sedmica", "progressive_weeks"), ("Pogoršava se kašljem, naprezanjem ili položajem", "worse_cough_posture")) if ep.get(k)], ["snnoop10"], "ubrzano"))
        if pf.get("immuno_cancer") and (ep.get("first_ever_or_new_type") or ep.get("progressive_weeks") or ep.get("pattern_change")):
            out.append(rule("R1.12", 1, "Nova glavobolja uz rak ili oslabljen imunitet", "Kod osoba sa rakom ili oslabljenim imunitetom nova ili promijenjena glavobolja traži pregled.", ["Naveli ste rak ili oslabljen imunitet u profilu"], ["snnoop10"], "ubrzano"))
        if pf.get("pregnant") and (inten >= 7 or ep.get("double_vision") or ep.get("sudden_vision_loss") or ep.get("aura") in ("vizuelna",)):
            out.append(rule("R1.13", 1, "Jaka glavobolja ili smetnje vida u trudnoći ili babinju", "U trudnoći i babinju jaka glavobolja ili smetnje vida mogu ukazivati na povišen krvni pritisak i traže pregled istog dana.", [f"Intenzitet {int(inten)}/10 ili smetnje vida"], ["snnoop10"], "ubrzano"))
        if ep.get("pattern_change"):
            out.append(rule("R1.14", 1, "Promjena obrasca glavobolje", "Nagla promjena učestalosti, jačine ili karaktera glavobolje traži razgovor sa ljekarom.", ["Prijavljena promjena obrasca"], ["snnoop10"], "ubrzano"))
        if inten >= 9 and ep.get("first_ever_or_new_type"):
            out.append(rule("R1.15", 1, "Veoma jaka nova glavobolja", "Veoma jaka glavobolja koja se javlja prvi put traži pregled.", [f"Intenzitet {int(inten)}/10", "Nova ili prvi put u životu"], ["snnoop10"], "ubrzano"))
    return out


# ---------- NIVO 2: obrasci (probni) ----------
def migraine_attack(e):
    d, c = n(e, "duration_min"), sum([e.get("side") == "jedna", e.get("quality") == "pulsirajuca", n(e, "intensity", 0) >= 4, bool(e.get("worse_activity"))])
    dd = e.get("nausea") or e.get("vomiting") or (e.get("photophobia") and e.get("phonophobia"))
    return bool(e.get("has_headache") and d is not None and 240 <= d <= 4320 and c >= 2 and dd)


def tth_attack(e):
    d = n(e, "duration_min")
    c = sum([e.get("side") == "obje", e.get("quality") == "pritiskajuca", 0 < n(e, "intensity", 0) <= 6, not e.get("worse_activity")])
    return bool(e.get("has_headache") and d is not None and 30 <= d <= 10080 and c >= 2 and not (e.get("nausea") or e.get("vomiting"))
                and not (e.get("photophobia") and e.get("phonophobia")))


def cluster_attack(e):
    d = n(e, "duration_min")
    return bool(e.get("has_headache") and e.get("side") == "jedna" and n(e, "intensity", 0) >= 8 and d is not None and 15 <= d <= 180 and (e.get("autonomic") or e.get("restless")))


def aura_attack(e):
    m = n(e, "aura_minutes")
    return bool(e.get("aura") in ("vizuelna", "osjetna", "govorna") and m is not None and 5 <= m <= 60)


def level2(eps):
    out = []
    hl = [e for e in eps if e.get("has_headache")]
    nm, nt, nc, na = (sum(f(e) for e in hl) for f in (migraine_attack, tth_attack, cluster_attack, aura_attack))
    if nm >= 5:
        out.append(rule("P2.1", 2, "Obrazac odgovara migreni bez aure (probno)", "Prema ICHD-3, migrena bez aure zahtijeva najmanje 5 napada koji ispunjavaju kriterijume trajanja, karaktera i pratećih simptoma. Dijagnozu postavlja ljekar.", [f"Napada koji odgovaraju kriterijumima: {nm}"], ["ichd3"]))
    elif nm >= 1:
        out.append(rule("P2.1b", 2, "Moguća migrena bez aure (premalo epizoda)", "Epizode odgovaraju opisu migrene, ali ICHD-3 traži najmanje 5 napada (sa manje je to „vjerovatna migrena“). Nastavite sa dnevnikom.", [f"Napada koji odgovaraju: {nm} od potrebnih 5"], ["ichd3"]))
    if na >= 2 and nm + na > 0:
        out.append(rule("P2.2", 2, "Obrazac sa aurom (probno)", "Reverzibilni vizuelni, osjetni ili govorni simptomi koji traju 5 do 60 minuta prije glavobolje odgovaraju opisu migrene sa aurom (najmanje 2 napada). Dijagnozu postavlja ljekar.", [f"Epizoda sa aurom: {na}"], ["ichd3"]))
    elif na == 1:
        out.append(rule("P2.2b", 2, "Moguća aura (jedna epizoda)", "Zabilježena je jedna epizoda sa aurom; za obrazac su potrebna najmanje 2 napada.", ["Epizoda sa aurom: 1"], ["ichd3"]))
    if nt >= 10:
        out.append(rule("P2.3", 2, "Obrazac odgovara tenzionoj glavobolji (probno)", "Obostrana, pritiskajuća, blaga do umjerena glavobolja bez mučnine, koja se ne pojačava aktivnošću. ICHD-3 traži najmanje 10 epizoda.", [f"Epizoda koje odgovaraju: {nt}"], ["ichd3"]))
    elif nt >= 1:
        out.append(rule("P2.3b", 2, "Moguća tenziona glavobolja (premalo epizoda)", "Epizode liče na tenzionu glavobolju, ali ICHD-3 traži najmanje 10 epizoda.", [f"Epizoda koje odgovaraju: {nt} od potrebnih 10"], ["ichd3"]))
    if nc >= 1:
        out.append(rule("P2.4", 2, "Obrazac nalik klaster glavobolji", "Veoma jak jednostrani bol oko oka koji traje 15 do 180 minuta uz suzenje, crvenilo oka ili nemir. Za dijagnozu je potrebno najmanje 5 napada, a pregled neurologa je preporučen.", [f"Epizoda koje odgovaraju: {nc}"], ["ichd3"], "ubrzano"))
    ve = [e for e in eps if vertigo(e)]
    bppv = sum(e.get("vertigo_type") == "kratki_polozaj" for e in ve)
    if bppv:
        out.append(rule("P2.5", 2, "Kratka vrtoglavica pri promjeni položaja glave (nalik BPPV)", "Kratki napadi (do oko minut) pri okretanju u krevetu, saginjanju ili gledanju uvis liče na pozicionu vrtoglavicu. Pregled može potvrditi i liječiti uzrok.", [f"Epizoda: {bppv}"], ["barany"]))
    vm = sum(1 for e in ve if e.get("vertigo_type") == "napadi" and 5 <= (n(e, "vertigo_minutes", 0) or 0) <= 4320 and (e.get("has_headache") or e.get("photophobia") or e.get("aura") not in (None, "", "nema")))
    if vm >= 2:
        out.append(rule("P2.6", 2, "Vrtoglavica uz simptome migrene (nalik vestibularnoj migreni)", "Napadi vrtoglavice od 5 minuta do 72 časa praćeni glavoboljom, osjetljivošću na svjetlo ili aurom. Za kriterijume je potrebno najmanje 5 epizoda.", [f"Epizoda: {vm}"], ["barany"]))
    mn = sum(1 for e in ve if e.get("vertigo_type") == "napadi" and 20 <= (n(e, "vertigo_minutes", 0) or 0) <= 720 and (e.get("hearing_change") or e.get("tinnitus_fullness")))
    if mn >= 2:
        out.append(rule("P2.7", 2, "Napadi vrtoglavice uz promjenu sluha ili zujanje (nalik Ménièreovoj bolesti)", "Napadi od 20 minuta do 12 časova uz zujanje, pritisak u uhu ili promjenu sluha. Potreban je pregled i audiometrija.", [f"Epizoda: {mn}"], ["barany"], "ubrzano"))
    return out


# ---------- NIVO 3: okidači, učestalost lijekova, nuspojave ----------
TRIGGERS = [
    ("sleep", "Manje od 6 sati sna", lambda e: n(e, "sleep_h") is not None and n(e, "sleep_h") < 6, lambda e: n(e, "sleep_h") is not None),
    ("stress", "Visok stres (4 ili 5 od 5)", lambda e: n(e, "stress") is not None and n(e, "stress") >= 4, lambda e: n(e, "stress") is not None),
    ("meal", "Preskočen obrok", lambda e: bool(e.get("skipped_meal")), lambda e: e.get("skipped_meal") is not None),
    ("alcohol", "Alkohol", lambda e: bool(e.get("alcohol")), lambda e: e.get("alcohol") is not None),
    ("water", "Manje od 1 litra tečnosti", lambda e: n(e, "water_l") is not None and n(e, "water_l") < 1, lambda e: n(e, "water_l") is not None),
    ("screen", "6 sati ili više ispred ekrana", lambda e: n(e, "screen_h") is not None and n(e, "screen_h") >= 6, lambda e: n(e, "screen_h") is not None),
    ("caffeine", "4 ili više kafa/energetskih pića", lambda e: n(e, "caffeine_cups") is not None and n(e, "caffeine_cups") >= 4, lambda e: n(e, "caffeine_cups") is not None),
    ("menses", "Menstruacija", lambda e: bool(e.get("menstruation")), lambda e: e.get("menstruation") is not None),
    ("weather", "Promjena vremena", lambda e: bool(e.get("weather")), lambda e: e.get("weather") is not None),
]
MOH = {"simple_analgesic": ("obični analgetici (paracetamol, aspirin, NSAIL)", 15), "triptan": ("triptani", 10), "ergot": ("ergotamini", 10),
       "opioid": ("opioidi", 10), "combination": ("kombinovani analgetici", 10)}


def level3_triggers(eps):
    out, ill = [], [e for e in eps if e.get("has_headache") or vertigo(e)]
    if len(ill) < 3:
        return out
    for key, label, pred, known in TRIGGERS:
        kn = [e for e in ill if known(e)]
        hit = sum(1 for e in kn if pred(e))
        if len(kn) >= 3 and hit / len(kn) >= 0.5:
            out.append(rule(f"T3.{key}", 3, f"Mogući okidač: {label}", "Ovaj faktor se javljao prije većine zabilježenih epizoda. To je opažanje iz vašeg dnevnika, ne dokaz uzroka; dnevnik ne poredi sa danima bez epizoda.",
                            [f"U {hit} od {len(kn)} epizoda sa unesenim podatkom"], []))
    return out


def level3_moh(eps, resolve, classes_of, now):
    days = {k: set() for k in MOH}
    for e in eps:
        if (now - when(e)).days >= 30:
            continue
        for m in e.get("meds_taken") or []:
            nm = m.get("name") if isinstance(m, dict) else m
            if not nm:
                continue
            for cls in classes_of(resolve(nm)):
                days[cls].add(when(e).date().isoformat())
    out = []
    for cls, (label, thr) in MOH.items():
        k = len(days[cls])
        if k >= thr:
            out.append(rule(f"T3.moh.{cls}", 3, "Učestala upotreba lijekova za glavobolju", f"ICHD-3 opisuje glavobolju zbog prekomjerne upotrebe lijekova kada se {label} koriste {thr} ili više dana mjesečno duže od 3 mjeseca. Razgovarajte sa ljekarom o terapiji; ne prekidajte lijekove sami.",
                            [f"Dana sa uzetim lijekom iz grupe ({label}) u posljednjih 30 dana: {k}"], ["ichd3"], "ubrzano"))
        elif k >= 0.8 * thr:
            out.append(rule(f"T3.moh.{cls}.near", 3, "Blizu praga učestale upotrebe lijekova", f"Koristite {label} na {k} dana u posljednjih 30 dana; ICHD-3 prag je {thr}.", [f"Dana: {k} od praga {thr}"], ["ichd3"]))
    return out


def level3_drugs(drug_infos, eps, now):
    """drug_infos: lista rezultata drugs.lookup za lijekove koje korisnik koristi."""
    out, rules = [], []
    since90 = [e for e in eps if (now - when(e)).days <= 90 and e.get("has_headache")]
    for info in drug_infos:
        terms, faers, statuses = {}, {}, []
        for p in info.get("parts", []):
            statuses.append(p.get("status", {}))
            for t in ((p.get("label") or {}).get("neuro") or []):
                terms.setdefault(t["term"], t)
            for t in ((p.get("faers") or {}).get("neuro") or []):
                faers[t["term"]] = {**t, "ingredient": p.get("generic")}
        item = {"name": info.get("name"), "ingredients": info.get("ingredients"), "known_alias": info.get("known_alias"), "classes": info.get("classes"),
                "label_neuro": list(terms.values()), "faers_neuro": sorted(faers.values(), key=lambda x: -x["count"])[:6], "status": statuses,
                "started_on": info.get("started_on"), "label_effective": [(p.get("label") or {}).get("effective") for p in info.get("parts", []) if p.get("label")]}
        out.append(item)
        sym = [t for t in terms if t in ("headache", "migraine", "dizziness", "vertigo")]
        started = info.get("started_on")
        if sym and started and since90:
            try:
                sd = datetime.fromisoformat(started[:10])
            except ValueError:
                sd = None
            if sd and (now - sd).days <= 45 and any(when(e) >= sd for e in since90):
                rules.append(rule(f"T3.drug.{info.get('name')}", 3, f"Vremenska povezanost sa novim lijekom: {info.get('name')}",
                                  "Zvanično uputstvo (FDA) navodi glavobolju ili vrtoglavicu među neželjenim dejstvima, a epizode su se javljale nakon početka ovog lijeka. Razgovarajte sa ljekarom; ne prekidajte terapiju sami.",
                                  [f"Počeo: {started}", "Pojmovi u uputstvu: " + ", ".join(sorted(sym))], ["openfda", "rxnorm"], "ubrzano"))
    return out, rules


# ---------- glavni ulaz ----------
def analyze(ep, profile, history, drug_infos=None, resolve=None, classes_of=None, now=None):
    """ep: trenutna epizoda ili None (analiza dnevnika); history: ranije epizode (dict), drug_infos: lista rezultata drugs.lookup."""
    now = now or datetime.utcnow()
    eps = list(history) + ([ep] if ep else [])
    r1 = level1(ep, profile) if ep else []
    r2 = level2([e for e in eps if (now - when(e)).days <= 365])
    r3 = level3_triggers([e for e in eps if (now - when(e)).days <= 90])
    if resolve and classes_of:
        r3 += level3_moh(eps, resolve, classes_of, now)
    drugs_out, dr = level3_drugs(drug_infos or [], eps, now)
    r3 += dr
    rules = r1 + r2 + r3
    best = max([r["urgency"] for r in rules if r["urgency"]] or ["rutinski"], key=lambda u: URG[u])
    headline = {"hitno": "Potrebna je hitna medicinska pomoć", "ubrzano": "Preporučen je pregled kod ljekara u najkraćem roku", "rutinski": "Nisu prepoznati znaci koji traže hitnu pomoć"}[best]
    return {"urgency": best, "headline": headline, "actions": ACTIONS[best], "rules": rules, "drugs": drugs_out,
            "episodes_considered": len(eps), "disclaimer": DISCLAIMER, "generated": now.isoformat(timespec="seconds")}
