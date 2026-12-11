"""Provjera lijekova preko stvarnih javnih API-ja: RxNorm (normalizacija naziva) i openFDA (uputstva i prijave nuspojava).
Pozivi idu jedan po jedan uz vremensko ograničenje, a odgovori se keširaju (SQLite). Ako API nije dostupan, sistem nastavlja sa lokalnim pravilima."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

from nlp import norm

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
UA = "NeuroSavjetnik-studentski-projekat"
RXNORM = "https://rxnav.nlm.nih.gov/REST"
OPENFDA = "https://api.fda.gov"
FDA_KEY = os.environ.get("OPENFDA_API_KEY", "")
TTL_OK, TTL_PARTIAL = timedelta(days=30), timedelta(hours=1)
CALL_TIMEOUT_S = 2.5
TOTAL_BUDGET_S = float(os.environ.get("NEURO_API_BUDGET", "6"))

with open(os.path.join(DATA, "drug_aliases.json"), encoding="utf-8") as f:
    _AL = json.load(f)
ALIASES, CLASSES = _AL["aliases"], _AL["classes"]
with open(os.path.join(DATA, "neuro_terms.json"), encoding="utf-8") as f:
    _NT = json.load(f)
LABEL_TERMS, MEDDRA_TERMS = _NT["label_terms"], _NT["meddra_terms"]
_LABEL_RX = re.compile(r"\b(" + "|".join(sorted(map(re.escape, LABEL_TERMS), key=len, reverse=True)) + r")s?\b", re.I)
SECTIONS = ["adverse_reactions", "warnings", "warnings_and_cautions", "precautions", "boxed_warning"]


def http_get_json(url, timeout=CALL_TIMEOUT_S):
    """Jedino mjesto gdje aplikacija izlazi na internet; testovi ga zamjenjuju."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def q(s):
    return urllib.parse.quote(s, safe=':"()')


# ---------- nazivi i klase ----------
def resolve(name):
    """Naziv koji je korisnik upisao -> {'ingredients': [...], 'combination': bool, 'known': bool}."""
    n = norm(name)
    n = re.sub(r"\b\d+([.,]\d+)?\s*(mg|g|mcg|ml|iu|tbl|tableta|tablete|kapsula)?\b", " ", n)
    n = re.sub(r"\s+", " ", n).strip()
    if n in ALIASES:
        a = ALIASES[n]
        return {"ingredients": a["ingredients"], "combination": bool(a.get("combination")), "known": True, "query": n}
    for k in sorted(ALIASES, key=len, reverse=True):
        if re.search(r"\b" + re.escape(k) + r"\b", n):
            a = ALIASES[k]
            return {"ingredients": a["ingredients"], "combination": bool(a.get("combination")), "known": True, "query": n}
    return {"ingredients": [n] if n else [], "combination": False, "known": False, "query": n}


def classes_of(res):
    """Klase sredstava relevantne za glavobolju zbog prekomjerne upotrebe lijekova."""
    out = set()
    for ing in res["ingredients"]:
        for cls, members in CLASSES.items():
            if ing in members:
                out.add(cls)
    if res.get("combination"):
        out.add("combination")
    return out


# ---------- pozivi ka API-jima ----------
def rx_lookup(term, timeout=CALL_TIMEOUT_S):
    d = http_get_json(f"{RXNORM}/rxcui.json?name={q(term)}&search=1", timeout)
    ids = (d.get("idGroup") or {}).get("rxnormId") or []
    if not ids:
        d = http_get_json(f"{RXNORM}/approximateTerm.json?term={q(term)}&maxEntries=1", timeout)
        cand = (d.get("approximateGroup") or {}).get("candidate") or []
        ids = [cand[0]["rxcui"]] if cand else []
    if not ids:
        return None
    rxcui, names = ids[0], []
    try:
        d = http_get_json(f"{RXNORM}/rxcui/{rxcui}/related.json?tty=IN", timeout)
        for g in (d.get("relatedGroup") or {}).get("conceptGroup") or []:
            names += [p["name"] for p in g.get("conceptProperties", [])]
    except (urllib.error.URLError, ValueError, KeyError):
        pass
    if not names:
        d = http_get_json(f"{RXNORM}/rxcui/{rxcui}/properties.json", timeout)
        n = (d.get("properties") or {}).get("name")
        names = [n] if n else []
    return {"rxcui": str(rxcui), "ingredients": names}


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.;])\s+|\n+", text) if s.strip()]


def parse_label(result):
    """Iz odgovora openFDA 'drug/label' izdvaja rečenice sa neurološkim pojmovima."""
    found, boxed = {}, bool(result.get("boxed_warning"))
    for sec in SECTIONS:
        for block in result.get(sec) or []:
            for s in _sentences(block):
                for m in _LABEL_RX.finditer(s):
                    term = m.group(1).lower()
                    lst = found.setdefault(term, [])
                    if len(lst) < 2 and s[:220] not in lst:
                        lst.append(s[:220])
    return {"effective": result.get("effective_time", ""), "boxed": boxed,
            "neuro": [{"term": t, "label_sr": LABEL_TERMS.get(t, t), "sentences": s} for t, s in sorted(found.items())]}


def fda_label(generic, timeout=CALL_TIMEOUT_S):
    s = f'openfda.generic_name:"{generic}"'
    key = f"&api_key={FDA_KEY}" if FDA_KEY else ""
    try:
        d = http_get_json(f"{OPENFDA}/drug/label.json?search={q(s)}&limit=1{key}", timeout)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    res = (d.get("results") or [None])[0]
    return parse_label(res) if res else None


def fda_faers(generic, timeout=CALL_TIMEOUT_S):
    s = f'patient.drug.openfda.generic_name:"{generic}"'
    key = f"&api_key={FDA_KEY}" if FDA_KEY else ""
    try:
        d = http_get_json(f"{OPENFDA}/drug/event.json?search={q(s)}&count=patient.reaction.reactionmeddrapt.exact&limit=1000{key}", timeout)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    rows = d.get("results") or []
    neuro = [{"term": r["term"], "label_sr": MEDDRA_TERMS[r["term"]], "count": r["count"]} for r in rows if r.get("term") in MEDDRA_TERMS]
    return {"neuro": sorted(neuro, key=lambda x: -x["count"])[:8], "terms_total": len(rows)}


# ---------- keš ----------
class DictCache:
    def __init__(self):
        self.d = {}

    def get(self, key):
        return self.d.get(key)

    def set(self, key, payload, fetched):
        self.d[key] = (payload, fetched)


def _fresh(entry, now):
    if not entry:
        return False
    payload, fetched = entry
    ttl = TTL_PARTIAL if payload.get("partial") else TTL_OK
    return now - datetime.fromisoformat(fetched) < ttl


def lookup_ingredient(generic, cache, now=None):
    """Podaci za jednu aktivnu supstancu; svaki dio nosi status: live | cache | greška (timeout, nedostupno) | nema podataka."""
    now = now or datetime.utcnow()
    key = f"ing:{generic}"
    hit = cache.get(key)
    if _fresh(hit, now):
        out = dict(hit[0])
        out["status"] = {k: ("cache" if v in ("live", "cache") else v) for k, v in out["status"].items()}
        return out
    jobs = [("rxnorm", rx_lookup), ("label", fda_label), ("faers", fda_faers)]
    out = {"generic": generic, "rxnorm": None, "label": None, "faers": None, "status": {}, "partial": False, "fetched": now.isoformat(timespec="seconds")}
    deadline = time.time() + TOTAL_BUDGET_S
    for name, fn in jobs:
        left = deadline - time.time()
        if left <= 0:
            out["status"][name], out["partial"] = "timeout", True
            continue
        try:
            val = fn(generic, min(CALL_TIMEOUT_S, left))
            out[name], out["status"][name] = val, ("live" if val else "nema podataka")
        except Exception as e:
            out["status"][name], out["partial"] = f"greška ({type(e).__name__})", True
    if any(v == "live" for v in out["status"].values()):
        cache.set(key, out, out["fetched"])
    return out


def lookup(name, cache, now=None):
    """Potpun odgovor za naziv lijeka koji je korisnik upisao."""
    res = resolve(name)
    parts = [lookup_ingredient(i, cache, now) for i in res["ingredients"][:3]]
    return {"name": name, "ingredients": res["ingredients"], "known_alias": res["known"], "combination": res["combination"],
            "classes": sorted(classes_of(res)), "parts": parts}
