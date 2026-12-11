"""NeuroSavjetnik - pokretanje jednim klikom: trazi slobodan port, pokrece server, otvara preglednik."""
import json, os, socket, subprocess, sys, time, urllib.error, urllib.request, webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
START = int(os.environ.get("NEURO_PORT", "5000"))
PORTS = range(START, START + 11)


def in_use(port):
    """Pravi test porta: pokusaj TCP veze (ne ide kroz proxy)."""
    with socket.socket() as sk:
        sk.settimeout(1)
        return sk.connect_ex(("127.0.0.1", port)) == 0


def health(port, timeout=2):
    """True = ovdje radi NeuroSavjetnik, False = port je slobodan, None = port zauzima drugi program."""
    if not in_use(port):
        return False
    try:  # ProxyHandler({}) = ignorise sistemski proxy (na Windowsu je to uzrok laznog "zauzeto")
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with op.open(f"http://127.0.0.1:{port}/api/health", timeout=timeout) as r:
            return True if json.loads(r.read().decode()).get("app") == "neurosavjetnik" else None
    except Exception:
        return None


def main():
    free = None
    for port in PORTS:
        h = health(port)
        if h:
            print(f"NeuroSavjetnik vec radi na portu {port} - otvaram preglednik.")
            webbrowser.open(f"http://127.0.0.1:{port}")
            return 0
        if h is False and free is None:
            free = port
        elif h is None:
            print(f"Port {port} zauzima drugi program - preskacem.")
    if free is None:
        print("Nema slobodnog porta u opsegu. Pokrenite ZAUSTAVI.bat pa probajte ponovo.")
        return 1
    url = f"http://127.0.0.1:{free}"
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    log = open(os.path.join(ROOT, "logs", "server.log"), "a", encoding="utf-8")
    env = dict(os.environ, NEURO_HOST="127.0.0.1", NEURO_PORT=str(free))
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, "backend", "app.py")], cwd=ROOT, env=env, stdout=log, stderr=log)
    for _ in range(40):
        time.sleep(0.5)
        if p.poll() is not None:
            print("Server se nije pokrenuo. Pogledajte logs\\server.log"); return 1
        if health(free) is True:
            break
    else:
        print("Server ne odgovara. Pogledajte logs\\server.log"); return 1
    print(f"NeuroSavjetnik radi na {url}  (zatvorite ovaj prozor ili pokrenite ZAUSTAVI.bat za gasenje)")
    webbrowser.open(url)
    try:
        p.wait()
    except KeyboardInterrupt:
        p.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
