"""Gasi samo NeuroSavjetnik servere (provjerava health odgovor), ne dira druge programe."""
import re, subprocess, sys
sys.path.insert(0, __file__.rsplit("\\", 1)[0] if "\\" in __file__ else ".")
from run import health, PORTS

out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True).stdout
done = 0
for port in PORTS:
    if health(port) is True:
        for m in re.finditer(rf":{port}\s+\S+\s+LISTENING\s+(\d+)", out):
            subprocess.run(["taskkill", "/F", "/PID", m.group(1)], capture_output=True)
            print(f"Ugasen NeuroSavjetnik na portu {port} (PID {m.group(1)})"); done += 1
print("Nema pokrenutog NeuroSavjetnika." if not done else "Zavrseno.")
