#!/usr/bin/env python3
"""Baut die gemeinsame Datei fehlercodes.json und kopiert sie zu JavaScript und PHP.

Aufruf: python3 -I werkzeuge/bauen.py [--pruefen]
Quellen in daten/: regeln.json (amtliche Texte), felder.json (Pfade),
erklaerungen.json (eigene Texte), aufbaufehler.json (eigene Texte zu Codes des
XML-Schemas und zu Rechnungen, die nicht geprüft wurden), allgemein.json (allgemeine
Hinweise), nachweise.json (Codes, die durch Testrechnungen belegt sind).
--pruefen schreibt nichts und meldet, ob die Dateien aktuell sind.
In jeder Anleitung müssen der Hinweis „Testversion …“ und der Stand der Regeln stehen.
Jede Erklärung zu einem Aufbaufehler muss in nachweise-aufbau.json für CII und UBL
belegt oder als ungeprüft markiert sein.
"""
import json
import os
import re
import sys

PAKET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIELE = ["daten/fehlercodes.json", "js/fehlercodes.json", "php/data/fehlercodes.json"]
HINWEISE = {
    "README.md": "Testversion. Nicht von Fachleuten geprüft, keine Steuer- oder Rechtsberatung.",
    "README.en.md": "Test version. Not reviewed by experts, no tax or legal advice.",
}
RANG = ["info", "warning", "error"]


def lesen(name):
    pfad = os.path.join(PAKET, "daten", name)
    if name == "nachweise.json" and not os.path.exists(pfad):
        return {}
    with open(pfad, encoding="utf-8") as f:
        return json.load(f)


def original(texte):
    """Ein Text, wenn CII und UBL (bis auf Satzzeichen) gleich lauten, sonst beide. Bei Peppol-Regeln keiner."""
    if not texte:
        return None
    if len(texte) == 1 or len({re.sub(r"\W", "", t).lower() for t in texte.values()}) == 1:
        return next(iter(texte.values()))
    return " / ".join(f"{syntax}: {t}" for syntax, t in texte.items())


def pruefe_text(code, text):
    if re.search(r"<|>|&\w+;|https?://|\.html", text) or text != " ".join(text.split()):
        sys.exit(f"{code}: Text enthält HTML, Links oder überflüssige Leerzeichen: {text}")
    if re.search(r"\b(oft|häufig\w*|üblich\w*|selten|often|common|usual|rarely)\b", text, re.I):
        sys.exit(f"{code}: Aussage zur Häufigkeit ohne Beleg: {text}")
    # Die Stufe steht im Bericht und war nicht in jeder Regelfassung gleich.
    if re.search(r"\b(nur|only)\b[^.]*\b(Warnung|Hinweis|warning|notice)\b", text, re.I):
        sys.exit(f"{code}: feste Aussage zur Stufe: {text}")


def erklaerung(code, x, sprachen):
    """Die geprüften Texte einer Erklärung je Sprache"""
    for s in sprachen:
        if not x[s]["missing"] or not x[s]["fix"]:
            sys.exit(f"{code}: Erklärung unvollständig ({s})")
        for t in [x[s]["missing"], *x[s]["fix"]]:
            pruefe_text(code, t)
    return {s: x[s] for s in sprachen}


def main():
    regeln, felder, erkl, aufbau, allg, nachweise = (lesen(n) for n in (
        "regeln.json", "felder.json", "erklaerungen.json", "aufbaufehler.json", "allgemein.json", "nachweise.json"))
    unbekannt = set(erkl) - set(regeln["regeln"])
    if unbekannt:
        sys.exit(f"Erklärung ohne amtliche Regel: {sorted(unbekannt)}")
    sprachen = list(allg["levels"])
    codes, benutzt = {}, set()
    for code, r in regeln["regeln"].items():
        if code.startswith("PEPPOL") == bool(r["text"]):
            sys.exit(f"{code}: Genau die Peppol-Regeln müssen ohne Originaltext sein (keine Lizenz)")
        e = {"level": max(r["stufe"].values(), key=RANG.index), "status": "technical", "original": original(r["text"])}
        if code in erkl:
            x = erkl[code]
            # belegt: Jede Syntax hat eine Testrechnung, und in mindestens einer schlägt die Regel an
            nachweis = nachweise.get(code, {})
            belegt = set(r["stufe"]) <= set(nachweis) and any("nie" not in n for n in nachweis.values())
            e.update(status="verified" if belegt else "unverified", fields=x["fields"], **erklaerung(code, x, sprachen))
            fehlend = set(x["fields"]) - set(felder)
            if fehlend:
                sys.exit(f"{code}: unbekannte Felder {fehlend}")
            benutzt |= set(x["fields"])
        elif not code.startswith(("CII-", "UBL-")):
            sys.exit(f"{code}: Erklärung fehlt (nur technische Regeln CII- und UBL- kommen ohne aus)")
        codes[code] = e

    # Aufbaufehler: ein Text oder der Name des Codes, dessen Text gilt. Die letzten Schritte sind bei allen gleich.
    for code, x in aufbau["codes"].items():
        x = aufbau["codes"][x] if isinstance(x, str) else x
        x = {s: {"missing": x[s]["missing"], "fix": x[s]["fix"] + aufbau["last_steps"][s]} for s in sprachen}
        codes[code] = {"level": "error", "status": "schema", "original": code, "fields": [], **erklaerung(code, x, sprachen)}
    gruende = {}
    for name, x in aufbau["reasons"].items():
        gruende[name] = {**{k: x[k] for k in ("level", "status", "original", "fields")}, **erklaerung(name, x, sprachen)}
        benutzt |= set(x["fields"])

    teile = {
        "rulesets": regeln["fassungen"],
        "levels": allg["levels"],
        "technical": allg["technical"],
        "unknown": allg["unknown"],
        "places": aufbau["places"],
        "reasons": gruende,
    }
    zeilen = [f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in teile.items()]
    for name, inhalt in (("fields", {k: v for k, v in felder.items() if k in benutzt}), ("codes", codes)):
        eintraege = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in inhalt.items())
        zeilen.append(f' {json.dumps(name)}: {{\n{eintraege}\n }}')
    ausgabe = "{\n" + ",\n".join(zeilen) + "\n}\n"

    veraltet, inhalt = [], ausgabe.encode()
    for z in ZIELE:
        pfad = os.path.join(PAKET, z)
        alt = open(pfad, "rb").read() if os.path.exists(pfad) else None
        if alt != inhalt:
            veraltet.append(z)
            if "--pruefen" not in sys.argv:
                os.makedirs(os.path.dirname(pfad), exist_ok=True)
                with open(pfad, "wb") as f:
                    f.write(inhalt)
    status = {}
    for e in codes.values():
        status[e["status"]] = status.get(e["status"], 0) + 1
    print(f"{len(codes)} Codes {status}, {len(benutzt)} Felder, {len(ausgabe) // 1024} KiB")
    if "--pruefen" in sys.argv and veraltet:
        sys.exit(f"Nicht aktuell: {veraltet} – bitte bauen.py ausführen")
    belege = lesen("nachweise-aufbau.json")
    offen = [f"{code} {s}" for code in [*aufbau["codes"], "no-scenario-matched"] for s in ("CII", "UBL") if s not in belege.get(code, {})]
    if offen:
        sys.exit(f"Weder belegt noch als ungeprüft markiert, bitte aufbaufehler.py ausführen: {offen}")
    stand = [regeln["fassungen"][k].split()[0] for k in list(regeln["fassungen"])[:3]]
    for ordner in ("", "js/", "php/"):
        for name, hinweis in HINWEISE.items():
            with open(os.path.join(PAKET, ordner + name), encoding="utf-8") as f:
                anleitung = f.read()
            fehlt = [x for x in (hinweis, *stand) if x not in anleitung]
            if fehlt:
                sys.exit(f"{ordner}{name}: Hinweis oder Stand der Regeln fehlt: {fehlt}")


main()
