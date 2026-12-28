#!/usr/bin/env python3
"""Übersetzt Prüfberichte mit JavaScript und PHP und prüft das Ergebnis unabhängig nach.

Aufruf: python3 -I werkzeuge/vergleichen.py <ordner|datei>…
1. Beide Ausgaben müssen Byte für Byte gleich sein, auf Deutsch und auf Englisch.
2. Wohlgeformte SVRL- und KoSIT-Berichte liest lxml noch einmal: gleiche Codes, gleiche
   Reihenfolge, höchste Stufe je Code, bei Aufbaufehlern dieselbe verletzte Regel, sonst
   derselbe Grund, warum es keine Meldungen gibt. Meldet außerdem unbekannte Codes.
3. Jeder genannte Name steht im Bericht in einer Meldung zu diesem Code.
"""
import collections
import json
import os
import re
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


def verletzte_regel(code, text, schritt):
    """Bei Aufbaufehlern die verletzte Regel. Manche Codes sagen nur, dass der Aufbau nicht stimmt."""
    if code == "schema-violation" and text.lstrip().startswith("cvc-"):
        return text.split(":")[0].strip()
    if code == "generic-error":
        return {"val-xml": "not-wellformed", "val-xsd": "schema-violation"}.get(schritt[:7], code)
    return code


def text_bis_meldung(befund):
    """KoSIT 2.0: Text bis zum Ende von <message>, dahinter steht der Fehlerbericht von Java."""
    text = befund.text or ""
    for kind in befund:
        text += kind.xpath("string()") if isinstance(kind.tag, str) else ""
        if kind.tag == XVRL + "message":
            break
        text += kind.tail or ""
    return text


def erwartet(pfad, codes):
    """Format, Meldungen (Code, Stufe, verletzte Regel) und Grund laut lxml, dazu die Texte je Code.
    None, wenn es kein wohlgeformter Bericht ist."""
    try:
        baum = etree.parse(pfad, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=True))
    except (etree.XMLSyntaxError, OSError):  # OSError: Bytes passen nicht zur Kodierung
        return None
    if baum.getroot().tag == KOSIT + "report":
        angepasst = {code: c.get("level") for c in baum.iter(SZENARIO + "customLevel") for code in c.xpath("string()").split()}
        meldungen = [(m.get("code"), angepasst.get(m.get("code")) or m.get("level"), m.xpath("string()"), m.get("id") or "") if m.tag == KOSIT + "message"
                     else (m.get("id"), m.get("flag"), "", "") for m in baum.iter(KOSIT + "message", SVRL + "failed-assert", SVRL + "successful-report")]
        grund = "no-scenario-matched" if any(True for _ in baum.iter(KOSIT + "noScenarioMatched")) else None
        abbruch = baum.xpath("//*[@class='processing-errors' or @code='PROCESSING_ERROR']")
        vollstaendig = not abbruch and (bool(meldungen) or baum.getroot().get("valid") == "true")
    elif baum.getroot().tag == XVRL + "reports" and baum.getroot().get(CVR + "status"):
        schritte = [(c.get("name"), s) for s in baum.getroot().findall(XVRL + "report") for c in s.findall(f"{XVRL}metadata/{XVRL}creator")]
        befunde = [(name, m) for name, s in schritte for m in s.findall(XVRL + "detection") if m.get("code")]
        meldungen = [(m.get("code"), m.get("severity"), text_bis_meldung(m), "") for name, m in befunde
                     if name == "apply-rules" or (name, m.get("code")) == ("parse-document", "not-wellformed")]
        ohne = any((name, m.get("code")) == ("detect-scenarios", "no-scenario-matched") for name, m in befunde)
        grund = "no-scenario-matched" if ohne else None
        vollstaendig = baum.getroot().get(CVR + "status") == "COMPLETED" and "compute-conformance" in dict(schritte)
    elif any(True for _ in baum.iter(SVRL + "schematron-output")):
        meldungen = [(m.get("id"), m.get("flag"), m.xpath("string()"), "") for m in baum.iter(SVRL + "failed-assert", SVRL + "successful-report")]
        grund = None
        abbruch = baum.xpath("//*[local-name()='processingError']")
        vollstaendig = not abbruch and (bool(meldungen) or any(True for _ in baum.iter(SVRL + "fired-rule")))
    else:
        return None
    stufen, texte = {}, collections.defaultdict(str)
    for code, flag, text, schritt in meldungen:
        if (code or "").startswith("cvc-"):
            code = code.removesuffix(" ")  # so mit Java auf Französisch
        elif code not in codes and code not in ("PROCESSING_ERROR", "rule-engine-error", "generic-error"):
            return None  # fremde Kennung: nicht unabhängig nachprüfbar
        regel = verletzte_regel(code, text, schritt)
        schema = regel.startswith("cvc-") or codes.get(regel, {}).get("status") == "schema"
        stufe = STUFE.get(flag) or ("error" if schema else codes.get(code, {"level": "unknown"})["level"])
        schluessel = (code, regel if schema else None)
        if schluessel not in stufen or RANG.index(stufe) > RANG.index(stufen[schluessel]):
            stufen[schluessel] = stufe
        texte[None if schema else code] += text + "\n"
    liste = [[code, stufe, regel] for (code, regel), stufe in stufen.items()]
    return ["svrl" if vollstaendig else "svrl-incomplete", liste, None if liste else grund], texte[None]


def kurz(ergebnis):
    """Das Ergebnis des Pakets in der Form von erwartet()"""
    return [ergebnis["format"], [[m["code"], m["level"], m["original"] if m["status"] == "schema" else None] for m in ergebnis["messages"]],
            ergebnis["reason"] and ergebnis["reason"]["code"]]


def erfundene_namen(ergebnis, texte):
    """Namen hinter „Betroffen:“, die in keiner Schema-Meldung stehen"""
    genannt = {n for m in ergebnis["messages"] for n in re.findall("„([^“]*)“", m["missing"].partition(" Betroffen: ")[2])}
    return [n for n in genannt if not re.search(r"""['"{:,]""" + re.escape(n) + r"""[}'",]""", texte)]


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
        # Ohne Meldungen darf nur "svrl" wie eine fehlerfreie Rechnung aussehen.
        if not ergebnis["messages"] and (ergebnis["format"] == "text") != ((ergebnis["reason"] or {}).get("code") == "no-code-found"):
            falsch.append(d)
        soll = erwartet(d, codes)
        if soll is not None:
            nachgeprueft += 1
            if kurz(ergebnis) != soll[0] or erfundene_namen(ergebnis, soll[1]):
                falsch.append(d)
    status = collections.Counter(gefunden.values())
    print(f"{len(dateien)} Eingaben {dict(formate)}: JavaScript und PHP ungleich: {len(ungleich)}")
    print(f"mit lxml nachgeprüft: {nachgeprueft}, abweichend: {len(falsch)}")
    print(f"{len(gefunden)} verschiedene Codes {dict(status)}", "unbekannt:", sorted(c for c, s in gefunden.items() if s == "unknown")[:20])
    for d in (ungleich + falsch)[:10]:
        print("  prüfen:", d)
    sys.exit(1 if ungleich or falsch else 0)


main()
