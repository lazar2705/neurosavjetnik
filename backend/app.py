"""NeuroSavjetnik: veb ekspertski sistem za praćenje neuroloških simptoma, okidača i terapije (Flask + SQLite).
Pomoć za praćenje i pripremu za pregled; NE postavlja dijagnozu i ne zamjenjuje ljekara."""
import json
import os
import re
import sqlite3
import sys
import time
import uuid
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, Response, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

import drugs
import engine
import nlp

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("NEURO_DATA", BASE)
DB = os.environ.get("NEURO_DB", os.path.join(DATA_DIR, "neuro.db"))
app = Flask(__name__, static_folder=os.path.join(BASE, "..", "frontend"), static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 256 * 1024


def load_secret():
    if os.environ.get("NEURO_SECRET"):
        return os.environ["NEURO_SECRET"]
    path = os.path.join(DATA_DIR, "secret.key")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        key = uuid.uuid4().hex + uuid.uuid4().hex
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(key)
        except OSError:
            pass
        return key


signer = URLSafeTimedSerializer(load_secret())
LOGIN_FAILS, MAX_FAILS, FAIL_WINDOW, LOCK_S = {}, 5, 600, 300
COMMON_PW = {"password", "password1", "12345678", "123456789", "qwerty123", "abcd1234", "lozinka1", "lozinka12", "lozinka123"}
NUM = {"intensity": (0, 10, int), "duration_min": (0, 43200, int), "aura_minutes": (0, 1440, int), "vertigo_minutes": (0, 43200, int), "sleep_h": (0, 24, float),
       "stress": (1, 5, int), "caffeine_cups": (0, 30, int), "water_l": (0, 10, float), "screen_h": (0, 24, float)}
ENUM = {"side": ("jedna", "obje", "promjenljivo"), "quality": ("pulsirajuca", "pritiskajuca", "probadajuca", "drugo"),
        "aura": ("nema", "vizuelna", "osjetna", "govorna", "motorna", "drugo"), "vertigo_type": ("nema", "kratki_polozaj", "napadi", "stalna")}
BOOL = ["has_headache", "worse_activity", "nausea", "vomiting", "photophobia", "phonophobia", "autonomic", "restless", "hearing_change", "tinnitus_fullness",
        "hearing_sudden", "thunderclap", "neck_stiff", "fever", "face_droop", "limb_weakness", "numbness_one_side", "speech_difficulty", "double_vision",
        "sudden_vision_loss", "seizure", "confusion_faint", "head_injury", "cant_walk", "eye_pain_vision", "first_ever_or_new_type", "progressive_weeks",
        "worse_cough_posture", "pattern_change", "alcohol", "skipped_meal", "menstruation", "weather"]


def now():
    return datetime.utcnow().isoformat(timespec="seconds")


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB, timeout=10)
        g.db.execute("PRAGMA busy_timeout=10000")
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


@app.after_request
def headers(resp):
    if request.path.endswith(".js"):  # Windows ponekad šalje .js kao text/plain, pa ga browser ne prihvata kao modul
        resp.headers["Content-Type"] = "text/javascript; charset=utf-8"
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Cache-Control", "no-store" if request.path.startswith("/api/") else "no-cache")
    return resp


def init():
    os.makedirs(os.path.dirname(os.path.abspath(DB)), exist_ok=True)
    con = sqlite3.connect(DB, timeout=10)
    try:
        con.execute("PRAGMA journal_mode=WAL")
    except sqlite3.DatabaseError:
        pass
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, pw TEXT, created TEXT, consent_ts TEXT);
    CREATE TABLE IF NOT EXISTS profile(username TEXT PRIMARY KEY, age INTEGER, sex TEXT, pregnant INTEGER DEFAULT 0, immuno_cancer INTEGER DEFAULT 0, migraine_history INTEGER DEFAULT 0, updated TEXT, birth_year INTEGER);
    CREATE TABLE IF NOT EXISTS regular_meds(id INTEGER PRIMARY KEY, username TEXT, name TEXT, dose TEXT, started_on TEXT);
    CREATE TABLE IF NOT EXISTS episodes(id INTEGER PRIMARY KEY, username TEXT, when_ts TEXT, data TEXT, urgency TEXT, rule_ids TEXT, created TEXT);
    CREATE INDEX IF NOT EXISTS ix_ep ON episodes(username, when_ts);
    CREATE TABLE IF NOT EXISTS drug_cache(key TEXT PRIMARY KEY, payload TEXT, fetched TEXT);
    """)
    try:  # migracija starijih baza bez kolone birth_year
        con.execute("ALTER TABLE profile ADD COLUMN birth_year INTEGER")
    except sqlite3.OperationalError:
        pass
    con.commit()
    con.close()


class SqlCache:
    """Keš odgovora API-ja u tabeli drug_cache."""
    def get(self, key):
        con = sqlite3.connect(DB, timeout=10)
        try:
            r = con.execute("SELECT payload, fetched FROM drug_cache WHERE key=?", (key,)).fetchone()
        finally:
            con.close()
        return (json.loads(r[0]), r[1]) if r else None

    def set(self, key, payload, fetched):
        con = sqlite3.connect(DB, timeout=10)
        try:
            con.execute("INSERT INTO drug_cache(key,payload,fetched) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload, fetched=excluded.fetched",
                        (key, json.dumps(payload, ensure_ascii=False), fetched))
            con.commit()
        finally:
            con.close()


# ---------- prijava ----------
def pw_error(pw, username=""):
    if len(pw) < 8:
        return "Lozinka mora imati najmanje 8 znakova."
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Lozinka mora sadržati bar jedno slovo i jedan broj."
    if pw.lower() == username.lower() or pw.lower() in COMMON_PW:
        return "Lozinka je previše uobičajena."
    return None


def make_token(u, pw_hash):
    return signer.dumps({"u": u, "v": pw_hash[-8:]})


def auth(f):
    @wraps(f)
    def w(*a, **k):
        try:
            p = signer.loads(request.headers.get("Authorization", "").replace("Bearer ", "", 1), max_age=12 * 3600)
        except (BadSignature, SignatureExpired):
            return jsonify(error="potrebna prijava"), 401
        u = db().execute("SELECT username, pw FROM users WHERE username=?", (p.get("u"),)).fetchone()
        if not u or u["pw"][-8:] != p.get("v"):
            return jsonify(error="potrebna prijava"), 401
        g.user = u["username"]
        return f(*a, **k)
    return w


def lock_wait(key):
    t = time.time()
    fails = [x for x in LOGIN_FAILS.get(key, []) if t - x < FAIL_WINDOW]
    LOGIN_FAILS[key] = fails
    if len(fails) >= MAX_FAILS:
        wait = int(LOCK_S - (t - fails[-1]))
        if wait > 0:
            return wait
        LOGIN_FAILS[key] = []
    return 0


@app.post("/api/register")
def api_register():
    b = request.get_json(silent=True) or {}
    u, pw = str(b.get("username", "")).strip(), str(b.get("password", ""))
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", u):
        return jsonify(error="Korisničko ime: 3-30 znakova (slova, brojevi, _ . -)."), 400
    if not b.get("consent"):
        return jsonify(error="Potrebna je saglasnost sa uslovima i napomenom da sistem ne zamjenjuje ljekara."), 400
    err = pw_error(pw, u)
    if err:
        return jsonify(error=err), 400
    try:
        by = parse_birth_year(b.get("birth_year"))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    if by is None:
        return jsonify(error="Unesite godinu rođenja."), 400
    if b.get("sex") not in ("m", "z"):
        return jsonify(error="Izaberite pol (muški ili ženski)."), 400
    if db().execute("SELECT 1 FROM users WHERE lower(username)=lower(?)", (u,)).fetchone():
        return jsonify(error="Korisničko ime je zauzeto."), 409
    h = generate_password_hash(pw)
    db().execute("INSERT INTO users(username,pw,created,consent_ts) VALUES(?,?,?,?)", (u, h, now(), now()))
    db().commit()
    save_profile(u, {"birth_year": by, "sex": b["sex"]})
    return jsonify(token=make_token(u, h), user=u)


@app.post("/api/login")
def api_login():
    b = request.get_json(silent=True) or {}
    u = str(b.get("username", "")).strip()
    key = (u.lower(), request.remote_addr)
    wait = lock_wait(key)
    if wait:
        return jsonify(error=f"Previše neuspjelih pokušaja. Pokušajte ponovo za {wait} s."), 429
    r = db().execute("SELECT * FROM users WHERE username=?", (u,)).fetchone()
    if not r or not check_password_hash(r["pw"], str(b.get("password", ""))):
        LOGIN_FAILS.setdefault(key, []).append(time.time())
        return jsonify(error="Pogrešno korisničko ime ili lozinka."), 401
    LOGIN_FAILS.pop(key, None)
    return jsonify(token=make_token(r["username"], r["pw"]), user=r["username"])


# ---------- profil i terapija ----------
def get_profile(u):
    r = db().execute("SELECT * FROM profile WHERE username=?", (u,)).fetchone()
    if not r:
        return {"age": None, "birth_year": None, "sex": None, "pregnant": False, "immuno_cancer": False}
    by = r["birth_year"]
    age = datetime.utcnow().year - by if by else r["age"]
    return {"age": age, "birth_year": by, "sex": r["sex"], "pregnant": bool(r["pregnant"]), "immuno_cancer": bool(r["immuno_cancer"])}


def parse_birth_year(v):
    """None ako nije uneseno; ValueError ako je neispravno."""
    if v in (None, ""):
        return None
    try:
        y = int(v)
    except (TypeError, ValueError):
        raise ValueError("Godina rođenja mora biti cijeli broj.")
    cur = datetime.utcnow().year
    if not cur - 120 <= y <= cur:
        raise ValueError(f"Godina rođenja mora biti između {cur - 120} i {cur}.")
    return y


def save_profile(u, b):
    """Upis profila; polja koja nisu poslata ostaju kakva su bila (pogodno za automatsko čuvanje)."""
    cur = get_profile(u)
    by = parse_birth_year(b["birth_year"]) if "birth_year" in b else cur["birth_year"]
    age = cur["age"]
    if "age" in b and "birth_year" not in b:
        try:
            age = int(b["age"]) if b.get("age") not in (None, "") else None
        except (TypeError, ValueError):
            raise ValueError("Neispravna starost.")
        if age is not None and not 0 < age < 121:
            raise ValueError("Starost mora biti između 1 i 120.")
        by = None
    if "sex" in b and b["sex"] not in ("m", "z"):
        raise ValueError("Pol mora biti muški ili ženski.")
    sex = b["sex"] if "sex" in b else cur["sex"]
    flags = {k: int(bool(b[k])) if k in b else int(cur[k]) for k in ("pregnant", "immuno_cancer")}
    if sex == "m":
        flags["pregnant"] = 0
    db().execute("INSERT INTO profile(username,age,sex,pregnant,immuno_cancer,updated,birth_year) VALUES(?,?,?,?,?,?,?) ON CONFLICT(username) DO UPDATE SET "
                 "age=excluded.age, sex=excluded.sex, pregnant=excluded.pregnant, immuno_cancer=excluded.immuno_cancer, updated=excluded.updated, birth_year=excluded.birth_year",
                 (u, age, sex, flags["pregnant"], flags["immuno_cancer"], now(), by))
    db().commit()


@app.get("/api/profile")
@auth
def api_profile():
    return jsonify(get_profile(g.user))


@app.put("/api/profile")
@auth
def api_profile_put():
    try:
        save_profile(g.user, request.get_json(silent=True) or {})
    except ValueError as e:
        return jsonify(error=str(e)), 400
    return jsonify(ok=True, profile=get_profile(g.user))


@app.get("/api/meds")
@auth
def api_meds():
    return jsonify([dict(r) for r in db().execute("SELECT id,name,dose,started_on FROM regular_meds WHERE username=? ORDER BY id", (g.user,))])


@app.post("/api/meds")
@auth
def api_meds_add():
    b = request.get_json(silent=True) or {}
    name = str(b.get("name", "")).strip()[:60]
    if len(name) < 2:
        return jsonify(error="Unesite naziv lijeka."), 400
    started = str(b.get("started_on") or "")[:10]
    if started:
        try:
            datetime.fromisoformat(started)
        except ValueError:
            return jsonify(error="Datum početka mora biti u obliku GGGG-MM-DD."), 400
    if db().execute("SELECT COUNT(*) n FROM regular_meds WHERE username=?", (g.user,)).fetchone()["n"] >= 20:
        return jsonify(error="Najviše 20 lijekova."), 400
    db().execute("INSERT INTO regular_meds(username,name,dose,started_on) VALUES(?,?,?,?)", (g.user, name, str(b.get("dose", ""))[:60], started or None))
    db().commit()
    return jsonify(ok=True)


@app.delete("/api/meds/<int:mid>")
@auth
def api_meds_del(mid):
    db().execute("DELETE FROM regular_meds WHERE id=? AND username=?", (mid, g.user))
    db().commit()
    return jsonify(ok=True)


@app.get("/api/drug")
@auth
def api_drug():
    name = str(request.args.get("name", "")).strip()[:60]
    if len(name) < 2:
        return jsonify(error="Unesite naziv lijeka."), 400
    return jsonify(drugs.lookup(name, SqlCache()))


# ---------- epizode i analiza ----------
def clean_episode(raw):
    ep = {}
    for k in BOOL:
        if k in raw:
            ep[k] = bool(raw[k])
    for k, (lo, hi, typ) in NUM.items():
        v = raw.get(k)
        if v in (None, ""):
            continue
        try:
            x = typ(float(v))
        except (TypeError, ValueError):
            raise ValueError(f"Neispravna vrijednost: {k}")
        if not lo <= x <= hi:
            raise ValueError(f"{k} mora biti između {lo} i {hi}.")
        ep[k] = x
    for k, allowed in ENUM.items():
        if raw.get(k) in allowed:
            ep[k] = raw[k]
    meds = []
    for m in (raw.get("meds_taken") or [])[:10]:
        nm = str(m.get("name") if isinstance(m, dict) else m or "").strip()[:60]
        if nm:
            meds.append({"name": nm})
    ep["meds_taken"] = meds
    ep["text"] = str(raw.get("text") or "")[:1000]
    try:
        ep["when"] = datetime.fromisoformat(str(raw.get("when"))[:19]).isoformat(timespec="seconds")
    except ValueError:
        ep["when"] = now()
    if "has_headache" not in ep:
        ep["has_headache"] = (ep.get("intensity") or 0) > 0
    return ep


def merge_text(ep):
    """Dodaje znake prepoznate u slobodnom tekstu (konzervativno: prijavljeni znak se uvijek računa)."""
    ex = nlp.extract(ep.get("text", ""))
    ep["_from_text"], ep["_terms"] = {}, ex["found"]
    for flag, phrase in ex["flags"].items():
        if flag in BOOL and not ep.get(flag):
            ep[flag] = True
            ep["_from_text"][flag] = phrase
    return ep


def history_of(u, days=365, limit=400, exclude=None):
    since = (datetime.utcnow() - timedelta(days=days)).isoformat(timespec="seconds")
    rows = db().execute("SELECT id, data FROM episodes WHERE username=? AND when_ts>=? ORDER BY when_ts DESC LIMIT ?", (u, since, limit)).fetchall()
    out = []
    for r in rows:
        if exclude is not None and r["id"] == exclude:
            continue
        e = json.loads(r["data"])
        e["id"] = r["id"]
        out.append(e)
    return out


def med_infos(u, ep, history):
    """Lijekovi: redovna terapija, lijekovi uzeti u epizodi i nedavni lijekovi iz dnevnika (najviše 6)."""
    names, started = {}, {}
    for r in db().execute("SELECT name, started_on FROM regular_meds WHERE username=?", (u,)):
        names[drugs.resolve(r["name"])["query"]] = r["name"]
        started[r["name"]] = r["started_on"]
    for e in ([ep] if ep else []) + history[:20]:
        for m in e.get("meds_taken") or []:
            names.setdefault(drugs.resolve(m["name"])["query"], m["name"])
    todo = list(names.values())[:6]
    cache = SqlCache()
    infos = []
    stop = time.time() + 10
    for nm in todo:
        if time.time() > stop:
            break
        info = drugs.lookup(nm, cache)
        info["started_on"] = started.get(nm)
        infos.append(info)
    return infos


def run_analysis(u, ep, exclude=None):
    pf, hist = get_profile(u), history_of(u, exclude=exclude)
    infos = med_infos(u, ep, hist)
    return engine.analyze(ep, pf, hist, infos, resolve=drugs.resolve, classes_of=drugs.classes_of)


@app.post("/api/extract")
@auth
def api_extract():
    return jsonify(nlp.extract(str((request.get_json(silent=True) or {}).get("text", ""))[:1000])["found"])


@app.post("/api/analyze")
@auth
def api_analyze():
    b = request.get_json(silent=True) or {}
    try:
        ep = merge_text(clean_episode(b.get("episode") or {}))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    t0 = time.perf_counter()
    res = run_analysis(g.user, ep)
    res["timing_ms"] = int((time.perf_counter() - t0) * 1000)
    res["extracted_terms"] = ep["_terms"]
    eid = None
    if b.get("save", True):
        stored = {k: v for k, v in ep.items() if not k.startswith("_")}
        stored["_from_text"] = ep["_from_text"]
        cur = db().execute("INSERT INTO episodes(username,when_ts,data,urgency,rule_ids,created) VALUES(?,?,?,?,?,?)",
                           (g.user, ep["when"], json.dumps(stored, ensure_ascii=False), res["urgency"], ",".join(r["id"] for r in res["rules"] if r["level"] == 1), now()))
        db().commit()
        eid = cur.lastrowid
    return jsonify(analysis=res, episode_id=eid)


@app.get("/api/episodes")
@auth
def api_episodes():
    rows = db().execute("SELECT id, when_ts, data, urgency FROM episodes WHERE username=? ORDER BY when_ts DESC LIMIT 200", (g.user,)).fetchall()
    out = []
    for r in rows:
        d = json.loads(r["data"])
        out.append({"id": r["id"], "when": r["when_ts"], "urgency": r["urgency"], "intensity": d.get("intensity"), "duration_min": d.get("duration_min"),
                    "has_headache": d.get("has_headache"), "vertigo_type": d.get("vertigo_type"), "meds_taken": d.get("meds_taken", []), "text": d.get("text", "")})
    return jsonify(out)


@app.get("/api/episodes/<int:eid>")
@auth
def api_episode_get(eid):
    r = db().execute("SELECT id, when_ts, data, urgency, rule_ids FROM episodes WHERE id=? AND username=?", (eid, g.user)).fetchone()
    if not r:
        return jsonify(error="Epizoda ne postoji."), 404
    d = json.loads(r["data"])
    d.pop("_from_text", None)
    return jsonify(id=r["id"], when=r["when_ts"], urgency=r["urgency"], rule_ids=[x for x in (r["rule_ids"] or "").split(",") if x], data=d)


@app.put("/api/episodes/<int:eid>")
@auth
def api_episode_put(eid):
    if not db().execute("SELECT 1 FROM episodes WHERE id=? AND username=?", (eid, g.user)).fetchone():
        return jsonify(error="Epizoda ne postoji."), 404
    try:
        ep = merge_text(clean_episode((request.get_json(silent=True) or {}).get("episode") or {}))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    res = run_analysis(g.user, ep, exclude=eid)
    res["extracted_terms"] = ep["_terms"]
    stored = {k: v for k, v in ep.items() if not k.startswith("_")}
    stored["_from_text"] = ep["_from_text"]
    db().execute("UPDATE episodes SET when_ts=?, data=?, urgency=?, rule_ids=? WHERE id=? AND username=?",
                 (ep["when"], json.dumps(stored, ensure_ascii=False), res["urgency"], ",".join(r["id"] for r in res["rules"] if r["level"] == 1), eid, g.user))
    db().commit()
    return jsonify(analysis=res, episode_id=eid)


@app.delete("/api/episodes/<int:eid>")
@auth
def api_episode_del(eid):
    db().execute("DELETE FROM episodes WHERE id=? AND username=?", (eid, g.user))
    db().commit()
    return jsonify(ok=True)


@app.get("/api/diary-analysis")
@auth
def api_diary_analysis():
    pf, hist = get_profile(g.user), history_of(g.user)
    return jsonify(engine.analyze(None, pf, hist, med_infos(g.user, None, hist), resolve=drugs.resolve, classes_of=drugs.classes_of))


@app.get("/api/report")
@auth
def api_report():
    """Izvještaj za ljekara: pregled dnevnika, obrasci, okidači, lijekovi (samo iz keša, bez novih poziva ka API-jima)."""
    days = min(365, max(7, int(request.args.get("days", 90) or 90)))
    pf, hist = get_profile(g.user), history_of(g.user, days)
    cache, infos = SqlCache(), []
    for nm in {drugs.resolve(m["name"])["query"]: m["name"] for e in hist for m in e.get("meds_taken", [])}.values():
        parts = [cache.get(f"ing:{i}") for i in drugs.resolve(nm)["ingredients"][:3]]
        infos.append({"name": nm, "ingredients": drugs.resolve(nm)["ingredients"], "classes": sorted(drugs.classes_of(drugs.resolve(nm))), "parts": [p[0] for p in parts if p]})
    an = engine.analyze(None, pf, hist, infos, resolve=drugs.resolve, classes_of=drugs.classes_of)
    hl = [e for e in hist if e.get("has_headache")]
    inten = [e["intensity"] for e in hl if e.get("intensity")]
    flagged = [{"when": e["when"], "text": e.get("text", "")[:200]} for e in hist if engine.level1(e, pf)]
    meds = {}
    for e in hist:
        for m in e.get("meds_taken", []):
            meds.setdefault(m["name"], set()).add(e["when"][:10])
    return jsonify({
        "period_days": days, "generated": now(), "profile": pf, "episodes": len(hist), "headache_episodes": len(hl),
        "avg_intensity": round(sum(inten) / len(inten), 1) if inten else None, "max_intensity": max(inten) if inten else None,
        "meds_taken_days": {k: len(v) for k, v in meds.items()}, "regular_meds": [dict(r) for r in db().execute("SELECT name,dose,started_on FROM regular_meds WHERE username=?", (g.user,))],
        "patterns": [r for r in an["rules"] if r["level"] == 2], "triggers": [r for r in an["rules"] if r["level"] == 3 and r["id"].startswith("T3.") and not r["id"].startswith("T3.moh") and not r["id"].startswith("T3.drug")],
        "medication_findings": [r for r in an["rules"] if r["id"].startswith("T3.moh") or r["id"].startswith("T3.drug")],
        "warning_episodes": flagged[:10], "disclaimer": engine.DISCLAIMER,
        "questions": ["Da li je potrebna dodatna dijagnostika (npr. pregled neurologa)?", "Da li je terapija koju koristim prikladna i da li postoji preventivna terapija?", "Koliko često smijem uzimati lijekove za bol?", "Koje okidače da pokušam da izbjegnem?"]})


@app.get("/api/export")
@auth
def api_export():
    data = {"exported": now(), "user": g.user, "profile": get_profile(g.user), "regular_meds": [dict(r) for r in db().execute("SELECT name,dose,started_on FROM regular_meds WHERE username=?", (g.user,))],
            "episodes": history_of(g.user, 3650, 5000)}
    return Response(json.dumps(data, ensure_ascii=False, indent=1), mimetype="application/json", headers={"Content-Disposition": f"attachment; filename=neurosavjetnik-{g.user}.json"})


@app.delete("/api/account")
@auth
def api_account_delete():
    b = request.get_json(silent=True) or {}
    r = db().execute("SELECT pw FROM users WHERE username=?", (g.user,)).fetchone()
    if not check_password_hash(r["pw"], str(b.get("password", ""))):
        return jsonify(error="Pogrešna lozinka."), 400
    for t in ("episodes", "regular_meds", "profile", "users"):
        db().execute(f"DELETE FROM {t} WHERE username=?", (g.user,))
    db().commit()
    return jsonify(ok=True)


@app.post("/api/password")
@auth
def api_password():
    b = request.get_json(silent=True) or {}
    r = db().execute("SELECT pw FROM users WHERE username=?", (g.user,)).fetchone()
    if not check_password_hash(r["pw"], str(b.get("old", ""))):
        return jsonify(error="Trenutna lozinka nije ispravna."), 400
    err = pw_error(str(b.get("new", "")), g.user)
    if err:
        return jsonify(error=err), 400
    h = generate_password_hash(str(b["new"]))
    db().execute("UPDATE users SET pw=? WHERE username=?", (h, g.user))
    db().commit()
    return jsonify(ok=True, token=make_token(g.user, h))


# ---------- javno ----------
@app.get("/api/rules")
def api_rules():
    """Pravila su javna: spisak nivoa, kriterijuma i izvora (transparentnost i objašnjivost)."""
    with open(os.path.join(BASE, "..", "data", "sources.json"), encoding="utf-8") as f:
        src = json.load(f)
    return jsonify({"disclaimer": engine.DISCLAIMER, "sources": src, "levels": [
        {"level": 1, "title": "Znaci upozorenja (hitnost)", "rules": ["R1.1 iznenadna najjača glavobolja", "R1.2 znaci moždanog udara", "R1.3 ukočen vrat uz temperaturu ili smetenost", "R1.4 povreda glave sa znacima", "R1.5 epileptični napad ili gubitak svijesti", "R1.6 vrtoglavica uz znake sa moždanog stabla", "R1.7 neprekidna vrtoglavica duža od 24 h", "R1.8 iznenadni pad sluha", "R1.9 bolno crveno oko sa promjenom vida", "R1.10 nova glavobolja poslije 50. godine", "R1.11 progresivna glavobolja ili vezana za naprezanje", "R1.12 rak ili oslabljen imunitet", "R1.13 trudnoća ili babinje", "R1.14 promjena obrasca", "R1.15 veoma jaka nova glavobolja"]},
        {"level": 2, "title": "Obrasci (probni)", "rules": ["P2.1 migrena bez aure (ICHD-3 1.1, najmanje 5 napada)", "P2.2 aura", "P2.3 tenziona glavobolja (najmanje 10 epizoda)", "P2.4 nalik klaster glavobolji", "P2.5 nalik BPPV", "P2.6 nalik vestibularnoj migreni", "P2.7 nalik Ménièreovoj bolesti"]},
        {"level": 3, "title": "Okidači, lijekovi, nuspojave", "rules": ["T3 okidači iz dnevnika (najmanje 3 epizode i 50% pojavljivanja)", "T3.moh učestala upotreba lijekova (prag 15 ili 10 dana mjesečno)", "T3.drug vremenska povezanost sa novim lijekom (openFDA)"]}]})


# ---------- provjera izvora i demo podaci ----------
_SRC = {"t": 0, "v": None}


@app.get("/api/sources-status")
def api_sources_status():
    """Javna provjera da li su RxNorm i openFDA dostupni (rezultat se kesira 60 s da se ne troši kvota)."""
    if _SRC["v"] and time.time() - _SRC["t"] < 60:
        return jsonify(_SRC["v"])
    out = {"checked": now(), "sources": []}
    for name, url in (("RxNorm", f"{drugs.RXNORM}/rxcui.json?name=ibuprofen&search=1"),
                      ("openFDA label", f"{drugs.OPENFDA}/drug/label.json?search=openfda.generic_name:%22ibuprofen%22&limit=1"),
                      ("openFDA event (FAERS)", f"{drugs.OPENFDA}/drug/event.json?search=patient.drug.openfda.generic_name:%22ibuprofen%22&count=patient.reaction.reactionmeddrapt.exact&limit=1")):
        t0 = time.perf_counter()
        try:
            drugs.http_get_json(url, 4)
            st = "ok"
        except Exception as e:
            st = f"greška ({type(e).__name__})"
        out["sources"].append({"name": name, "status": st, "ms": int((time.perf_counter() - t0) * 1000)})
    _SRC.update(t=time.time(), v=out)
    return jsonify(out)


DEMO = [  # (dana unazad, jačina, trajanje min, strana, karakter, mučnina, fotofobija, san, stres, lijek)
    (2, 7, 600, "jedna", "pulsirajuca", True, True, 5, 4, "Brufen"), (6, 6, 480, "jedna", "pulsirajuca", True, True, 5.5, 4, "Brufen"),
    (9, 8, 720, "jedna", "pulsirajuca", True, True, 4.5, 5, "Brufen"), (13, 5, 300, "jedna", "pulsirajuca", True, False, 5, 3, ""),
    (17, 7, 540, "jedna", "pulsirajuca", True, True, 5, 4, "Brufen"), (21, 4, 180, "obje", "pritiskajuca", False, False, 7, 2, "")]


@app.post("/api/demo-episodes")
@auth
def api_demo_episodes():
    """Dodaje primjer dnevnika radi isprobavanja obrazaca; svaka epizoda je označena sa [DEMO] i može se obrisati."""
    for d, inten, dur, side, q, nau, ph, sl, st, med in DEMO:
        when = (datetime.utcnow() - timedelta(days=d)).replace(microsecond=0).isoformat()
        ep = clean_episode({"when": when, "intensity": inten, "duration_min": dur, "side": side, "quality": q, "nausea": nau, "photophobia": ph,
                            "worse_activity": side == "jedna", "sleep_h": sl, "stress": st, "meds_taken": [{"name": med}] if med else [], "text": "[DEMO] primjer unosa"})
        db().execute("INSERT INTO episodes(username,when_ts,data,urgency,rule_ids,created) VALUES(?,?,?,?,?,?)", (g.user, ep["when"], json.dumps(ep, ensure_ascii=False), "rutinski", "", now()))
    db().commit()
    return jsonify(ok=True, added=len(DEMO))


@app.delete("/api/demo-episodes")
@auth
def api_demo_delete():
    n = 0
    for r in db().execute("SELECT id, data FROM episodes WHERE username=?", (g.user,)).fetchall():
        if str(json.loads(r["data"]).get("text", "")).startswith("[DEMO]"):
            db().execute("DELETE FROM episodes WHERE id=?", (r["id"],)); n += 1
    db().commit()
    return jsonify(ok=True, deleted=n)


@app.get("/api/health")
def api_health():
    return jsonify(ok=True, app="neurosavjetnik", time=now())


@app.route("/")
def index():
    return app.send_static_file("index.html")


init()
if __name__ == "__main__":
    host, port = os.environ.get("NEURO_HOST", "127.0.0.1"), int(os.environ.get("NEURO_PORT", "5000"))
    try:
        app.run(host=host, port=port, debug=os.environ.get("NEURO_DEBUG") == "1", use_reloader=False, threaded=True)
    except OSError as e:
        sys.exit(f"Server se ne moze pokrenuti na portu {port}: {e}\nVjerovatno je port zauzet. Pokrenite ZAUSTAVI.bat ili POKRENI.bat.")
