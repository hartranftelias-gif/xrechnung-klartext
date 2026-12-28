#!/usr/bin/env python3
"""Übersetzt Prüfberichte mit JavaScript und PHP und prüft das Ergebnis unabhängig nach.

Aufruf: python3 -I werkzeuge/vergleichen.py <ordner|datei>…
1. Beide Ausgaben müssen Byte für Byte gleich sein, auf Deutsch und auf Englisch.
2. Wohlgeformte SVRL- und KoSIT-Berichte liest lxml noch einmal: gleiche Codes, gleiche
   Reihenfolge, höchste Stufe je Code. Meldet außerdem unbekannte Codes.
"""
import collections
import json
import os
import subprocess
import sys

from lxml import etree

PAKET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RANG = ["unknown", "info", "warning", "error"]
STUFE = {"fatal": "error", "error": "error", "warning": "warning", "information": "info", "info": "info"}
SVRL = "{http://purl.oclc.org/dsdl/svrl}"
KOSIT = "{http://www.xoev.de/de/validator/varl/1}"
SZENARIO = "{http://www.xoev.de/de/validator/framework/1/scenarios}"
XVRL = "{http://www.xproc.org/ns/xvrl}"  # Bericht des KoSIT-Validators ab 2.0
CVR = "{urn:conformatron:cvr:draft}"


def erwartet(pfad, codes):
    """Format, Codes und Stufen laut lxml oder None, wenn es kein wohlgeformter Bericht ist."""
    try:
        baum = etree.parse(pfad, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=True))
    except (etree.XMLSyntaxError, OSError):  # OSError: Bytes passen nicht zur Kodierung
        return None
    if baum.getroot().tag == KOSIT + "report":
        angepasst = {code: c.get("level") for c in baum.iter(SZENARIO + "customLevel") for code in c.xpath("string()").split()}
        meldungen = [(m.get("code"), angepasst.get(m.get("code")) or m.get("level")) if m.tag == KOSIT + "message" else (m.get("id"), m.get("flag"))
                     for m in baum.iter(KOSIT + "message", SVRL + "failed-assert", SVRL + "successful-report")]
        abbruch = baum.xpath("//*[@class='processing-errors' or @code='PROCESSING_ERROR']")
        vollstaendig = not abbruch and (bool(meldungen) or baum.getroot().get("valid") == "true")
    elif baum.getroot().tag == XVRL + "reports" and baum.getroot().get(CVR + "status"):
        schritte = [(c.get("name"), s) for s in baum.getroot().findall(XVRL + "report") for c in s.findall(f"{XVRL}metadata/{XVRL}creator")]
        meldungen = [(m.get("code"), m.get("severity")) for name, s in schritte if name == "apply-rules"
                     for m in s.findall(XVRL + "detection") if m.get("code")]
        vollstaendig = baum.getroot().get(CVR + "status") == "COMPLETED" and "compute-conformance" in dict(schritte)
    elif any(True for _ in baum.iter(SVRL + "schematron-output")):
        meldungen = [(m.get("id"), m.get("flag")) for m in baum.iter(SVRL + "failed-assert", SVRL + "successful-report")]
        abbruch = baum.xpath("//*[local-name()='processingError']")
        vollstaendig = not abbruch and (bool(meldungen) or any(True for _ in baum.iter(SVRL + "fired-rule")))
    else:
        return None
    stufen = {}
    for code, flag in meldungen:
        if code not in codes and code not in ("PROCESSING_ERROR", "schema-violation", "rule-engine-error") and not (code or "").startswith("cvc-"):
            return None  # fremde Kennung: nicht unabhängig nachprüfbar
        stufe = STUFE.get(flag) or codes.get(code, {"level": "unknown"})["level"]
        if code not in stufen or RANG.index(stufe) > RANG.index(stufen[code]):
            stufen[code] = stufe
    return ["svrl" if vollstaendig else "svrl-incomplete", [[c, s] for c, s in stufen.items()]]


def main():
    dateien = []
    for p in sys.argv[1:]:
        dateien += [p] if os.path.isfile(p) else sorted(os.path.join(o, d) for o, _, ds in os.walk(p) for d in ds)
    dateien = [os.path.abspath(d) for d in dateien]
    liste = "\n".join(dateien).encode()
    tests = os.path.join(PAKET, "tests")
    aus = []
    for befehl in (["node", "vergleich.js"], ["php", "vergleich.php"]):
        r = subprocess.run(befehl, input=liste, capture_output=True, cwd=tests)
        if r.returncode:
            sys.exit(f"{befehl}: {(r.stderr or r.stdout).decode(errors='replace')[-2000:]}")
        aus.append(r.stdout.split(b"\n")[:-1])
    if len(aus[0]) != len(dateien) or len(aus[1]) != len(dateien):
        sys.exit(f"Zeilen fehlen: {len(dateien)} Dateien, {len(aus[0])} JavaScript, {len(aus[1])} PHP")
    ungleich = [d for d, a, b in zip(dateien, *aus) if a != b]
    with open(os.path.join(PAKET, "daten", "fehlercodes.json"), encoding="utf-8") as f:
        codes = json.load(f)["codes"]
    falsch, nachgeprueft, formate, status, gefunden = [], 0, collections.Counter(), collections.Counter(), {}
    for d, zeile in zip(dateien, aus[0]):
        _, ergebnis, _ = json.loads(zeile)
        formate[ergebnis["format"]] += 1
        for m in ergebnis["messages"]:
            gefunden[m["code"]] = m["status"]
        soll = erwartet(d, codes)
        if soll is not None:
            nachgeprueft += 1
            if [ergebnis["format"], [[m["code"], m["level"]] for m in ergebnis["messages"]]] != soll:
                falsch.append(d)
    status = collections.Counter(gefunden.values())
    print(f"{len(dateien)} Eingaben {dict(formate)}: JavaScript und PHP ungleich: {len(ungleich)}")
    print(f"mit lxml nachgeprüft: {nachgeprueft}, abweichend: {len(falsch)}")
    print(f"{len(gefunden)} verschiedene Codes {dict(status)}", "unbekannt:", sorted(c for c, s in gefunden.items() if s == "unknown")[:20])
    for d in (ungleich + falsch)[:10]:
        print("  prüfen:", d)
    sys.exit(1 if ungleich or falsch else 0)


main()
