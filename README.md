# NeuroSavjetnik

Web ekspertski sistem za praćenje neuroloških simptoma (glavobolje, vrtoglavica), okidača i terapije, uz pripremu za pregled kod ljekara.
Pravila (IF–THEN, 3 nivoa) + **stvarni javni podaci**: RxNorm (normalizacija naziva lijeka) i openFDA (zvanična uputstva i prijave neželjenih događaja FAERS).
**Ne postavlja dijagnozu i ne zamjenjuje ljekara.**

## Pokretanje (Windows)
1. Instalirajte Python 3.10+ (python.org, označite "Add to PATH").
2. Dvaput kliknite `POKRENI.bat` (prvi put instalira Flask; potreban internet). Otvara se http://127.0.0.1:5000
3. Gašenje: zatvorite prozor ili `ZAUSTAVI.bat`.

Ručno: `pip install -r requirements.txt` pa `python backend/app.py`.

## Kako radi
- `backend/engine.py` – motor pravila: nivo 1 znaci upozorenja (hitnost), nivo 2 obrasci (ICHD-3, Bárány), nivo 3 okidači, učestala upotreba lijekova, nuspojave unijete terapije. Svaki rezultat navodi aktivirana pravila, činjenice i izvore.
- `backend/drugs.py` – pozivi ka RxNorm i openFDA, paralelno, ukupni budžet 2,5 s, keš u SQLite, status svakog izvora (uživo / keš / istek / greška). Ako API ne radi, aplikacija nastavlja sa lokalnim pravilima.
- `backend/nlp.py` – prepoznavanje znakova upozorenja u slobodnom tekstu (ključne riječi + negacija, bez ML-a).
- `data/` – rječnik lijekova (naši nazivi → generički), prevodi termina, spisak izvora.
- Opciona promjenljiva `OPENFDA_API_KEY` povećava kvotu openFDA.

## Funkcije
- Registracija (godina rođenja i pol: muški/ženski) i profil sa automatskim čuvanjem
- Unos epizode u tri koraka, procjena hitnosti uz objašnjenje pravila
- Provjera lijekova u RxNorm i openFDA bazama (keš i status izvora)
- Dnevnik: pretraga, filteri (hitnost, period, datum od/do), sortiranje, izmjena, brisanje, preuzimanje CSV
- Pregled: dani sa lijekom (30 dana), statistika po mjesecima, grafik jačine bola
- Redovna terapija sa dugmetom "Uzeo/la sam" koje upisuje uzimanje lijeka u dnevnik
- Izvještaj za ljekara (štampa ili PDF), izvoz podataka (JSON), brisanje naloga
- Stranica "O aplikaciji", pravila i izvori

## Testovi
`python -m unittest discover -s tests` (44 testa; mrežni pozivi su u testovima simulirani).

## Ograničenja (važno za odbranu)
- Medicinska pravila su probna i **treba da ih pregleda ljekar** (vidi `docs/MEDICINSKA_PRAVILA.md`).
- Rječnik lokalnih naziva lijekova je ograničen i treba ga provjeriti sa farmaceutom.
- FAERS prijave ne dokazuju uzrok. Ograničenja openFDA: 240 zahtjeva/min i 1000/dan bez ključa.
- Aplikacija nije testirana pod opterećenjem niti hostovana; za javni domen treba HTTPS (npr. iza Render/Railway/Nginx) i `NEURO_SECRET`.

## Dokaz da su podaci stvarni
- U aplikaciji: **Pravila i izvori → Provjeri dostupnost izvora** (živi pozivi ka RxNorm i openFDA sa vremenom odziva), a svaki rezultat prikazuje trajanje analize i status svakog izvora (uživo / keš / greška).
- Iz komandne linije: `python scripts/provjera_api.py Brufen Topamax` ispisuje stvarne odgovore (sastojak, termini iz FDA uputstva, najčešće FAERS prijave).
- Za isprobavanje obrazaca: **Dnevnik → Dodaj demo epizode** (6 epizoda označenih [DEMO], uklanjaju se jednim klikom). To su primjeri unosa korisnika, ne podaci o lijekovima.

## Objava (GitHub + javni domen sa HTTPS-om)
GitHub (u folderu projekta):
```
git init
git add .
git commit -m "NeuroSavjetnik"
git branch -M main
git remote add origin https://github.com/KORISNIK/neurosavjetnik.git
git push -u origin main
```
Hosting sa HTTPS-om (npr. Render.com, besplatan plan): New → Blueprint, izaberite repozitorijum; `render.yaml` je spreman. Napomena: na besplatnom planu baza (SQLite) se briše pri restartu, pa je pogodno za demonstraciju, ne za trajno čuvanje. Docker: `docker build -t neuro . && docker run -p 8000:8000 -v neurodata:/data neuro`.

## Struktura interfejsa (`frontend/`)
ES moduli bez build koraka. `index.html` (ljuska), `css/app.css` (dizajn tokeni, svijetli/tamni režim, responzivno),
`js/` – `main`, `router` (hash ruter, lijeno učitavanje ekrana), `store` (stanje + localStorage preference), `api`, `shell` (navigacija/drawer), `shortcuts`,
`ui/` (`toast`, `modal` sa hvatanjem fokusa, `skeleton` i prazna stanja, `chart` u čistom SVG-u), `views/` (prijava, pregled, unos u 3 koraka, dnevnik sa pretragom/filterima/sortiranjem, terapija, izvještaj, pravila, nalog).
Prečice: `N` novi unos, `D` dnevnik, `/` pretraga, `Ctrl+Enter` slanje, `Esc` zatvaranje, `?` lista prečica.
