"""Izdvajanje neuroloških pojmova iz slobodnog teksta (pravila i ključne riječi, bez mašinskog učenja).
Tekst se normalizuje (mala slova, bez dijakritika) pa se traže poznate fraze uz jednostavno prepoznavanje negacije."""
import re
import unicodedata

NEG = {"nema", "nemam", "bez", "nije", "nisam", "nista"}

# (oznaka u epizodi, naziv za prikaz, fraze bez dijakritika; ijekavski i ekavski oblici)
TERMS = [
    ("neck_stiff", "ukočen vrat", ["ukocen vrat", "ukocenost vrata", "ukocen je vrat", "vrat mi je ukocen", "ukocenje vrata"]),
    ("fever", "povišena temperatura", ["groznic", "vrucin", "povisena temperatura", "imam temperaturu", "temperatura 38", "temperatura 39", "temperatura 40"]),
    ("thunderclap", "iznenadna najjača glavobolja", ["najgora glavobolja", "najjaca glavobolja", "kao grom", "udarac groma", "iznenada i veoma jaka", "eksplozij"]),
    ("limb_weakness", "slabost ruke ili noge", ["slabost ruke", "slabost noge", "klonula ruka", "klonula noga", "ne mogu da podignem ruku", "oduzeta ruka", "oduzeta noga"]),
    ("numbness_one_side", "utrnulost jedne strane tijela", ["utrnula ruka", "utrnula noga", "utrnulost jedne strane", "trnjenje jedne strane", "utrnuo desni", "utrnuo lijevi", "utrnuo levi"]),
    ("speech_difficulty", "otežan govor", ["otezan govor", "ne mogu da govorim", "zaplece jezik", "zapliće jezik", "nerazgovjetan govor", "nerazumljiv govor", "nerazgovetan govor"]),
    ("face_droop", "iskrivljeno lice", ["iskrivljeno lice", "iskrivljena usta", "iskrivljen osmijeh", "iskrivljen osmeh", "spustio se ugao usta"]),
    ("double_vision", "dvoslike", ["dvoslik", "duple slike", "vidim duplo"]),
    ("sudden_vision_loss", "iznenadni gubitak vida", ["izgubio sam vid", "izgubila sam vid", "gubitak vida", "ne vidim na jedno oko", "iznenadna slijepoca", "iznenadna slepoca"]),
    ("seizure", "epileptični napad", ["epilepticn", "konvulzij", "napad sa grcevima", "napad grcevi"]),
    ("confusion_faint", "gubitak svijesti ili smetenost", ["izgubio svijest", "izgubila svijest", "izgubio svest", "izgubila svest", "onesvijestio", "onesvijestila", "onesvestio", "onesvestila", "zbunjen", "zbunjena", "dezorijent", "ne znam gdje sam", "ne znam gde sam"]),
    ("head_injury", "povreda glave", ["udario glavu", "udarila glavu", "udarac u glavu", "povreda glave", "povrijedio glavu", "povredio glavu", "pao sam i udario"]),
    ("cant_walk", "ne mogu da hodam ili stojim", ["ne mogu da hodam", "ne mogu da stojim", "padam na jednu stranu", "ne mogu stajati"]),
    ("vomiting", "povraćanje", ["povracam", "povracao", "povracala", "povracanje"]),
    ("nausea", "mučnina", ["mucnin", "muka mi je", "mucno mi je"]),
    ("photophobia", "osjetljivost na svjetlost", ["osjetljiv na svjetlo", "osjetljiva na svjetlo", "smeta mi svjetlo", "smeta mi svetlo", "osetljiv na svetlo", "fotofobij"]),
    ("phonophobia", "osjetljivost na zvuk", ["smeta mi zvuk", "smeta mi buka", "osjetljiv na zvuk", "osetljiv na zvuk", "osjetljiva na buku"]),
    ("tinnitus_fullness", "zujanje u ušima", ["zujanje u usima", "zuji mi u usima", "zvonjava u usima", "pritisak u uhu", "zacepljeno uho"]),
    ("hearing_change", "promjena sluha", ["slabije cujem", "slabije cujem na", "pad sluha", "gluvoca", "izgubio sluh", "izgubila sluh"]),
]


def norm(text):
    t = (text or "").lower().replace("đ", "dj")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", t)


def extract(text):
    """Vraća {'flags': {oznaka: fraza}, 'found': [{'flag', 'label', 'phrase'}]}; negirane fraze (npr. 'bez groznice') se preskaču."""
    t = norm(text)
    flags, found = {}, []
    for flag, label, phrases in TERMS:
        for ph in phrases:
            p = norm(ph)
            for m in re.finditer(re.escape(p), t):
                before = t[:m.start()].split()[-3:]
                if any(w in NEG for w in before) and not p.startswith("ne "):
                    continue
                if flag not in flags:
                    flags[flag] = t[m.start():m.end() + 12].strip()
                    found.append({"flag": flag, "label": label, "phrase": ph})
                break
    return {"flags": flags, "found": found}
