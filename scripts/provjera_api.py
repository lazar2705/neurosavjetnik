"""Dokaz da aplikacija koristi STVARNE podatke: poziva RxNorm i openFDA za nekoliko lijekova i ispisuje stvarne odgovore.
Pokretanje:  python scripts/provjera_api.py [naziv lijeka ...]"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
import drugs

names = sys.argv[1:] or ["Brufen", "Imigran", "Topamax", "Betaserc"]
for n in names:
    t0 = time.perf_counter()
    r = drugs.lookup(n, drugs.DictCache())
    ms = int((time.perf_counter() - t0) * 1000)
    print(f"\n=== {n} -> {', '.join(r['ingredients'])}  ({ms} ms)")
    for p in r["parts"]:
        print("  statusi:", p["status"])
        if p.get("rxnorm"):
            print("  RxNorm :", p["rxnorm"])
        lab = (p.get("label") or {}).get("neuro") or []
        print("  uputstvo (neurološki termini):", ", ".join(t["term"] for t in lab) or "-")
        fa = (p.get("faers") or {}).get("neuro") or []
        print("  FAERS (top):", ", ".join(f"{t['term']} ({t['count']})" for t in sorted(fa, key=lambda x: -x['count'])[:5]) or "-")
