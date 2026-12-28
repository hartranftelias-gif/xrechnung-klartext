#!/usr/bin/env python3
"""Liest alle Regeln aus den offiziellen Schematron-Dateien nach daten/regeln.json.

Aufruf: python3 -I werkzeuge/regeln_lesen.py <arbeitsverzeichnis> daten/regeln.json
Das Arbeitsverzeichnis stammt von regeln_holen.sh.
Je Code: Herkunft, Syntax, Stufe und Originaltext. Es wird nichts formuliert.
Die Peppol-Regeln stehen dort ohne Originaltext, denn OpenPEPPOL nennt dafür keine Lizenz.
"""
import difflib
import json
import re
import sys
from lxml import etree

SCH = "{http://purl.oclc.org/dsdl/schematron}"
STUFE = {"fatal": "error", "warning": "warning", "information": "info"}
# Dieselben Fassungen wie in regeln_holen.sh. Bei neuen Fassungen in beiden Dateien ändern.
CEN_NEU = "1.3.17.1 vom 20.12.2026 (Commit 07682d7, noch nicht veröffentlicht)"
CEN_ALT = ["1.3.16", "1.3.15", "1.3.14.2", "1.3.13", "1.3.12"]
KOSIT = "2.6.0 vom 31.08.2026"
PEPPOL = "3.0.21"


def text(assertion):
    """Regeltext; eingesetzte Werte (value-of, name) erscheinen als …"""
    teile = [assertion.text or ""]
    for kind in assertion:
        if isinstance(kind.tag, str):
            teile.append("…" if kind.tag in (SCH + "value-of", SCH + "name") else "".join(kind.itertext()))
        teile.append(kind.tail or "")
    return " ".join("".join(teile).split())


def lesen(datei):
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    regeln = {}
    for a in etree.parse(datei, parser).iter(SCH + "assert", SCH + "report"):
        code, stufe = a.get("id"), STUFE[a.get("flag")]
        if code in regeln:
            sys.exit(f"Code doppelt in {datei}: {code}")
        regeln[code] = (stufe, text(a))
    return regeln


def aehnlich(a, b):
    """0 bis 1, ohne den Code am Anfang und ohne Satzzeichen."""
    a, b = (re.sub(r"\W+", " ", re.sub(r"^\[[^\]]*\]", "", x)).strip().lower() for x in (a, b))
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def schluessel(code):
    return [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", code)]


def fassung_vergleichen(datei, muster, fassung):
    """Warnt, wenn die Quelle eine andere Fassung nennt als oben eingetragen."""
    with open(datei, encoding="utf-8") as f:
        m = re.search(muster, f.read())
    nennt = m.group(1) if m else "keine"
    if nennt != fassung.split()[0]:
        print(f"ACHTUNG: In {datei} steht Fassung {nennt}, oben in regeln_lesen.py {fassung}")


def main():
    basis, ziel = sys.argv[1:3]
    en = f"{basis}/quellen/eInvoicing-EN16931"
    fassung_vergleichen(f"{en}/ubl/schematron/preprocessed/EN16931-UBL-validation-preprocessed.sch", r"Schematron version (\S+)", CEN_NEU)
    fassung_vergleichen(f"{basis}/quellen/xrechnung-schematron/CHANGELOG.md", r"## v(\d\S*)", KOSIT)
    fassung_vergleichen(f"{basis}/quellen/peppol/PEPPOL-EN16931-UBL.sch", r"release (\d+[\d.]*\d)", PEPPOL)
    saetze = []
    for syntax in ("CII", "UBL"):
        s = syntax.lower()
        saetze.append(("EN 16931", CEN_NEU, syntax, lesen(f"{en}/{s}/schematron/preprocessed/EN16931-{syntax}-validation-preprocessed.sch")))
        saetze.append(("XRechnung", KOSIT, syntax, lesen(f"{basis}/build/build/schematron/{s}/XRechnung-{syntax}-validation.sch")))
    aktuell = {c for *_, r in saetze for c in r}
    heute = {(syntax, c): t for _, _, syntax, r in saetze for c, (_, t) in r.items()}
    for fassung in CEN_ALT:  # neueste zuerst: Der jüngste Wortlaut eines entfallenen Codes gewinnt
        for syntax in ("CII", "UBL"):
            r = lesen(f"{basis}/alt/{fassung}-{syntax.lower()}.sch")
            saetze.append(("EN 16931", fassung, syntax, {c: v for c, v in r.items() if c not in aktuell}))
            for c, (_, t) in r.items():
                if (syntax, c) in heute and aehnlich(t, heute[syntax, c]) < 0.9:
                    print(f"Regeltext geändert, {c} {syntax} in {fassung}: {t}")

    regeln = {}
    for werk, fassung, syntax, satz in saetze:
        for code, (stufe, wortlaut) in satz.items():
            if code.startswith("PEPPOL"):
                werk_code = "Peppol-Regel in XRechnung"
            else:
                werk_code = werk
            e = regeln.setdefault(code, {"regelwerk": werk_code, "stufe": {}, "text": {}})
            if fassung in CEN_ALT:
                e.setdefault("bis", fassung)
            e["stufe"].setdefault(syntax, stufe)
            if not code.startswith("PEPPOL"):
                e["text"].setdefault(syntax, wortlaut)
    aus = {
        "fassungen": {
            "EN 16931 (CEN)": CEN_NEU,
            "XRechnung-Schematron (KoSIT)": KOSIT,
            "Peppol BIS Billing (in XRechnung eingemischt)": PEPPOL,
            "Entfallene Codes": "CEN " + ", ".join(reversed(CEN_ALT)),
        },
        "regeln": {c: regeln[c] for c in sorted(regeln, key=schluessel)},
    }
    with open(ziel, "w", encoding="utf-8") as f:
        json.dump(aus, f, ensure_ascii=False, indent=1)
        f.write("\n")
    alt = [c for c in regeln if "bis" in regeln[c]]
    print(len(regeln), "Codes, davon", len(alt), "nur in älteren Fassungen:", " ".join(sorted(alt, key=schluessel)))


main()
