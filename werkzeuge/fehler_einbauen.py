#!/usr/bin/env python3
"""Baut absichtlich Fehler in Kopien des Codes ein und prüft, ob die Tests sie bemerken.

Aufruf: python3 werkzeuge/fehler_einbauen.py js|php [arbeitsordner]
Je Änderung entsteht eine eigene Kopie des Pakets, das Original bleibt unberührt.
Ausgegeben werden die Änderungen, die kein Test bemerkt hat. Diese einzeln ansehen:
Entweder fehlt ein Test, oder die Änderung ändert das Verhalten gar nicht.
Schlägt nur ein Test mit Zeitgrenze an, läuft er noch einmal allein: Auf einem
ausgelasteten Rechner reißt die Grenze auch ohne Fehler im Code.
"""
import concurrent.futures
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

PAKET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIEL = {
    "js": ("js/index.js", ["node", "--test", "--test-reporter=tap"], "js"),
    "php": ("php/src/Translator.php", ["php", "tests/run.php"], "php"),
}
ZEITTESTS = re.compile(r"^(riesiger SVRL-Bericht|riesige bösartige (Eingaben|Aufbaufehler))")
GRENZE = 25  # Sekunden je Testlauf; eingebaute Endlosschleifen gelten danach als bemerkt
SPEICHER = "ulimit -d 1500000"  # KiB je Prozess, sonst füllen Endlosschleifen den ganzen Speicher
TAUSCH = [
    (r"===", "!=="), (r"!==", "==="), (r"&&", "||"), (r"\|\|", "&&"),
    (r" < ", " <= "), (r" < ", " > "), (r" > ", " >= "), (r" > ", " < "), (r" <= ", " < "), (r" >= ", " > "),
    (r"\btrue\b", "false"), (r"\bfalse\b", "true"), (r"\bnull\b", "'x'"),
    (r" \+ (\d+)", r" + \g<1>1"), (r" - (\d+)", r" - \g<1>1"), (r" \+ (\d+)", ""), (r" - (\d+)", ""),
    (r"\+\+", "--"), (r"--(?!>)", "++"), (r"\{(\d),(\d+)\}", r"{\1,\1}"), (r"\{0,99\}", "{0,9}"),
    (r"'g'", "''"), (r"/g;", "/;"), (r"\[ (\\+t)", r"[\1"), (r"\bcontinue;", ";"), (r"\bbreak;", ";"),
    (r"'[\w-]+=?'", "'falsch'"),
    (r"!(?=[a-zA-Z$(])", ""), (r"\? (.+?) : (.+?)([;,)])", r"? \2 : \1\3"),
]


def aenderungen(quelle):
    zeilen = quelle.split("\n")
    im_kommentar = False
    for nr, z in enumerate(zeilen):
        kahl = z.strip()
        if kahl.startswith("/*"):
            im_kommentar = True
        if im_kommentar or kahl.startswith("//") or not kahl or kahl in ("}", "{", "];", ");", "});"):
            if "*/" in kahl:
                im_kommentar = False
            continue
        for muster, ersatz in TAUSCH:
            for m in re.finditer(muster, z):
                neu = z[:m.start()] + m.expand(ersatz) + z[m.end():]
                if neu != z:
                    yield nr, z, neu
        # ganze Anweisung löschen
        if kahl.endswith(";") and not re.match(r"(const|let|use|namespace|return|private|public|import|require|module|declare|break|continue)\b", kahl):
            yield nr, z, ""


def pruefen(auftrag):
    art, nr, alt, neu, basis = auftrag
    datei, befehl, ordner = ZIEL[art]
    kopie = tempfile.mkdtemp(dir=basis)
    try:
        for teil in (art, "tests"):
            shutil.copytree(os.path.join(basis, "vorlage", teil), os.path.join(kopie, teil))
        os.symlink(os.path.join(basis, "vorlage", "daten"), os.path.join(kopie, "daten"))  # lesen die Tests nur
        pfad = os.path.join(kopie, datei)
        with open(pfad, encoding="utf-8") as f:
            zeilen = f.read().split("\n")
        zeilen[nr] = neu
        with open(pfad, "w", encoding="utf-8") as f:
            f.write("\n".join(zeilen))
        lauf = subprocess.Popen(["sh", "-c", f"{SPEICHER}; exec {' '.join(befehl)}"], cwd=os.path.join(kopie, ordner),
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            ausgabe = lauf.communicate(timeout=GRENZE)[0].decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            os.killpg(lauf.pid, signal.SIGKILL)  # samt Unterprozessen, sonst rechnen Endlosschleifen ewig weiter
            lauf.communicate()
            return "Zeit", auftrag
        if lauf.returncode == 0:
            return "nicht bemerkt", auftrag
        namen = re.findall(r"^(?:FEHLER: |not ok \d+ - )(.+)$", ausgabe, re.M)
        return "nur Zeitgrenze" if namen and all(ZEITTESTS.match(n) for n in namen) else "bemerkt", auftrag
    finally:
        shutil.rmtree(kopie)


def main():
    art = sys.argv[1]
    basis = sys.argv[2] if len(sys.argv) > 2 else tempfile.gettempdir()
    basis = tempfile.mkdtemp(prefix="fehler-", dir=basis)
    for teil in (art, "tests", "daten"):
        shutil.copytree(os.path.join(PAKET, teil), os.path.join(basis, "vorlage", teil), ignore=shutil.ignore_patterns("node_modules", "vendor"))
    with open(os.path.join(basis, "vorlage", ZIEL[art][0]), encoding="utf-8") as f:
        quelle = f.read()
    auftraege = [(art, nr, alt, neu, basis) for nr, alt, neu in aenderungen(quelle)]
    ohne = pruefen((art, 0, "", quelle.split("\n")[0], basis))
    if ohne[0] != "nicht bemerkt":
        sys.exit("Schon ohne Änderung schlagen Tests fehl – Abbruch.")
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        ergebnis = list(pool.map(pruefen, auftraege))
    ergebnis = [pruefen(e[1]) if e[0] == "nur Zeitgrenze" else e for e in ergebnis]
    ueberlebt = [e[1] for e in ergebnis if e[0] == "nicht bemerkt"]
    zeit = sum(e[0] in ("Zeit", "nur Zeitgrenze") for e in ergebnis)
    print(f"{art}: {len(ergebnis)} Fehler eingebaut, {len(ergebnis) - len(ueberlebt)} bemerkt (davon {zeit} nur an der Zeit), {len(ueberlebt)} nicht bemerkt")
    for _, nr, alt, neu, _ in ueberlebt:
        print(f"  Zeile {nr + 1}: {alt.strip()}\n        →  {neu.strip() or '(gelöscht)'}")
    shutil.rmtree(basis)


main()
