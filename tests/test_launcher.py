import os, subprocess, sys, time, unittest, urllib.request, json, tempfile
ROOT = os.path.join(os.path.dirname(__file__), "..")

class Launcher(unittest.TestCase):
    def test_server_starts_and_identifies_itself(self):
        env = dict(os.environ, NEURO_PORT="5073", NEURO_DB=os.path.join(tempfile.mkdtemp(), "l.db"))
        p = subprocess.Popen([sys.executable, os.path.join(ROOT, "backend", "app.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(30):
                try:
                    j = json.loads(urllib.request.urlopen("http://127.0.0.1:5073/api/health", timeout=1).read())
                    break
                except Exception:
                    time.sleep(0.3)
            self.assertEqual(j["app"], "neurosavjetnik")
            self.assertIn(b"NeuroSavjetnik", urllib.request.urlopen("http://127.0.0.1:5073/").read())
        finally:
            p.terminate()

    def test_bat_files_are_ascii_crlf(self):
        for f in ("POKRENI.bat", "ZAUSTAVI.bat"):
            b = open(os.path.join(ROOT, f), "rb").read()
            b.decode("ascii"); self.assertIn(b"\r\n", b)
