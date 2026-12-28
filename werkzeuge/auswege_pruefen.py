#!/usr/bin/env python3
"""Hilft jeder Ausweg, den eine Erklärung nennt?

Viele Erklärungen nennen mehrere Wege, einen Fehler zu beheben („A oder B“, „weglassen“,
„alternativ“). Dieses Skript baut zu jedem Weg eine Rechnung: erst der Fehler, dann genau
dieser eine Weg. Die amtliche Prüfung muss den Code vorher melden und danach nicht mehr,
und die Rechnung muss danach so fehlerfrei sein wie die Grundfassung. Nennt der Weg einen Wert, z. B. einen
Code, muss er wörtlich in der deutschen und der englischen Erklärung stehen.
Ebenso geprüft: Was die Erklärung ausschließt, muss die Prüfung wirklich ablehnen.
Die Wege stehen in auswege.py. Dauer: etwa drei Minuten.

Aufruf: python3 -I werkzeuge/auswege_pruefen.py <arbeitsverzeichnis> [CODE …]
"""
import json
import os
import re
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import testrechnungen  # noqa: E402
from validieren import validieren  # noqa: E402

MEHRERE = re.compile(r"\b(oder|weglassen|entfernen|alternativ|möglich)\b", re.I)
WEGE, OHNE = [], {}


def ausweg(codes, name, *aenderungen, fehler=None, basis=None, nur=None, statt=False, hilft=True, nennt=None, ursache=None, teil=False, dann=()):
    """Ein Weg für einen oder mehrere Codes (durch Leerzeichen getrennt).

    fehler: eigene Änderungen, die den Fehler erzeugen, sonst die aus testfaelle.py
    statt:  aenderungen ersetzen den Fehler, statt auf ihm aufzubauen
    hilft:  False für etwas, das die Erklärung ausschließt
    nennt:  dieser Wert muss in den Schritten der Erklärung stehen
    ursache: dieser Wert muss in der Beschreibung des Fehlers stehen
    teil:   Die Änderung betrifft absichtlich nur eine Stelle, andere Regeln dürfen sich melden
    dann:   genau diese Codes werden nach der Änderung gemeldet
    """
    for code in codes.split():
        for syntax in (nur,) if nur else ("cii", "ubl"):
            if (code, syntax) in testrechnungen.FAELLE:
                grund, fassung, falsch = testrechnungen.FAELLE[code, syntax]
                WEGE.append({"code": code, "syntax": syntax, "name": name, "basis": basis or grund, "fassung": fassung, "fehler": falsch if fehler is None else fehler,
                             "aenderungen": aenderungen, "statt": statt, "hilft": hilft, "nennt": nennt, "ursache": ursache, "teil": teil, "dann": set(dann)})


def ohne(codes, grund):
    """Erklärungen mit mehreren Schritten, aber ohne prüfbaren zweiten Weg."""
    OHNE.update(dict.fromkeys(codes.split(), grund))


def main():
    arbeit, nur = sys.argv[1], set(sys.argv[2:])
    testrechnungen.lade_faelle()
    pfad = os.path.join(HIER, "auswege.py")
    with open(pfad, encoding="utf-8") as f:
        exec(compile(f.read(), pfad, "exec"), {**vars(testrechnungen), "ausweg": ausweg, "ohne": ohne})
    texte = json.load(open(os.path.join(testrechnungen.PAKET, "daten", "erklaerungen.json"), encoding="utf-8"))
    maengel = []
    if not nur:
        geprueft = {w["code"] for w in WEGE}
        for code, e in texte.items():
            if (len(e["de"]["fix"]) > 1 or MEHRERE.search(" ".join(e["de"]["fix"]))) and code not in geprueft and code not in OHNE:
                maengel.append(f"KEIN WEG GEPRÜFT {code}: {' / '.join(e['de']['fix'])}")

    baue = testrechnungen.bauer(arbeit)
    je_fassung = {}
    wege = [w for w in WEGE if not nur or w["code"] in nur]
    for i, w in enumerate(wege):
        for sprache in ("de", "en") if w["nennt"] else ():
            if w["nennt"] not in " ".join(texte[w["code"]][sprache]["fix"]):
                maengel.append(f"TEXT NENNT DEN WERT NICHT {w['code']} {sprache}: {w['nennt']}")
        for sprache in ("de", "en") if w["ursache"] else ():
            if w["ursache"] not in texte[w["code"]][sprache]["missing"]:
                maengel.append(f"TEXT NENNT DIE URSACHE NICHT {w['code']} {sprache}: {w['ursache']}")
        try:
            vor = baue(w["syntax"], w["basis"], w["fehler"]).xml("Fehler")
            nach = baue(w["syntax"], w["basis"], w["aenderungen"] if w["statt"] else (*w["fehler"], *w["aenderungen"])).xml("Ausweg")
        except LookupError as e:
            maengel.append(f"NICHT GEBAUT {w['code']} {w['syntax']} „{w['name']}“: {e}")
            continue
        je_fassung.setdefault(w["fassung"], {}).update({f"{i}-vor": vor, f"{i}-nach": nach, f"{w['syntax']}-{w['basis']}": baue(w["syntax"], w["basis"]).xml("Grundfassung")})
    ergebnis = {}
    with tempfile.TemporaryDirectory() as tmp:
        for fassung, rechnungen in je_fassung.items():
            for name, e in validieren(arbeit, rechnungen, os.path.join(tmp, str(fassung)), (fassung,) if fassung else ("cen", "xr")).items():
                ergebnis[fassung, name] = {"ABBRUCH"} if None in e.values() else {c for codes in e.values() for c in codes}
    for i, w in enumerate(wege):
        if (w["fassung"], f"{i}-vor") not in ergebnis:
            continue
        vor, nach, grund = (ergebnis[w["fassung"], name] for name in (f"{i}-vor", f"{i}-nach", f"{w['syntax']}-{w['basis']}"))
        rest, wo = sorted(nach - grund), f"{w['code']} {w['syntax']} „{w['name']}“"
        if w["code"] not in vor or "ABBRUCH" in vor | nach:
            maengel.append(f"FEHLER NICHT NACHGESTELLT {wo}: {sorted(vor)} {sorted(nach)}")
        elif (w["code"] in nach) == w["hilft"]:
            maengel.append(f"{'HILFT NICHT' if w['hilft'] else 'HILFT DOCH'} {wo}: {rest}")
        elif w["hilft"] and not w["teil"] and set(rest) != w["dann"]:
            maengel.append(f"DANACH GEMELDET {wo}: {rest or 'nichts'}")
    for m in maengel:
        print(m)
    print(f"{len(wege)} Wege zu {len({w['code'] for w in wege})} Codes geprüft, {len(maengel)} Mängel")
    sys.exit(1 if maengel else 0)


main()
