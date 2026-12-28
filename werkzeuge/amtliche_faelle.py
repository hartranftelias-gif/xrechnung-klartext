#!/usr/bin/env python3
"""Vergleicht das Paket mit den Prüffällen, die CEN und KoSIT ihren Regeln selbst beilegen.

CEN: kleine Rechnungen mit dem erwarteten Ergebnis (error, warning oder success).
KoSIT: ganze Rechnungen mit Anweisungen, was zu ändern ist und welcher Code danach erscheinen
muss oder nicht erscheinen darf (Format des KoSIT-Werkzeugs xml-mutate).
Das Skript prüft alle Fälle amtlich und übersetzt die Berichte mit JavaScript und PHP.
Außerdem vergleicht es unsere Felder mit der Stelle, die der amtliche Bericht zu jedem Fehler nennt.

Aufruf: python3 -I werkzeuge/amtliche_faelle.py <arbeitsverzeichnis>
"""
import copy
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

from lxml import etree

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
from validieren import syntax, validieren  # noqa: E402

NS = "{http://difi.no/xsd/vefa/validator/1.0}"
STUFE = {"error": ["error"], "fatal": ["error"], "warning": ["warning"], "success": [None]}
GEMELDET, NICHT = ["error", "warning", "info"], [None]
UEBERALL = {"BR-CL-03": "UBL: jeder Betrag, das steht im Text", "PEPPOL-EN16931-R008": "jedes leere Element"}
FREMD = re.compile("^CreditNote/InvoiceLine|TaxRepresentativeParty/PartyIdentification|PayeeParty/Party/|RegistrationAddress")  # sieht EN 16931 dort nicht vor
SYNTAX = {"CrossIndustryInvoice": "cii", "Invoice": "ubl", "CreditNote": "ublCreditNote"}


def lesen(ordner):
    for datei in sorted(glob.glob(os.path.join(ordner, "**", "*.xml"), recursive=True)):
        yield os.path.relpath(datei, ordner), etree.parse(datei, etree.XMLParser(resolve_entities=False, no_network=True))


def faelle_cen(ordner):
    """[(Quelle, Rechnung, {Code: erlaubte Stufen})]"""
    for datei, baum in lesen(ordner):
        for nr, test in enumerate(baum.getroot().findall(NS + "test"), 1):
            soll = {e.text.strip(): STUFE[etree.QName(e).localname] for e in test.find(NS + "assert")
                    if isinstance(e.tag, str) and etree.QName(e).localname in STUFE}
            rechnung = next(e for e in test if isinstance(e.tag, str) and e.tag != NS + "assert")
            # neu einlesen, sonst schleppt die Rechnung den Namensraum der Testdatei mit
            yield f"CEN {datei} Fall {nr}", etree.tostring(etree.fromstring(etree.tostring(rechnung, with_tail=False))), soll


def faelle_kosit(ordner):
    for datei, baum in lesen(ordner):
        for nr, pi in enumerate(baum.xpath("//processing-instruction('xmute')")):
            angaben = re.findall(r'([\w-]+)\s*=\s*"([^"]*)"', pi.text)
            a = dict(angaben)
            soll = {c.split(":")[-1]: stufen for k, stufen in (("schematron-valid", NICHT), ("schematron-invalid", GEMELDET))
                    for c in re.split(r"[,\s]+", a.get(k, "")) if c}
            for wert in a["values"].split(a.get("separator", ",")) if a["mutator"] == "code" else [None]:
                neu = copy.deepcopy(baum)
                # Die Anweisung gilt für das nächste Element.
                ziel = next(e for e in neu.xpath("//processing-instruction('xmute')")[nr].itersiblings() if isinstance(e.tag, str))
                attribute = [w for k, w in angaben if k == "attribute"]
                if a["mutator"] in ("code", "empty") and attribute:
                    ziel.set(attribute[0], (wert or "").strip())
                elif a["mutator"] == "code":
                    ziel.text = wert.strip()
                elif a["mutator"] == "remove" and attribute:
                    for name in attribute:
                        del ziel.attrib[name]
                elif a["mutator"] == "remove":
                    ziel.getparent().remove(ziel)
                elif a["mutator"] == "empty":
                    for kind in list(ziel):
                        ziel.remove(kind)
                    ziel.text = None
                elif a["mutator"] != "identity":
                    raise ValueError(f"{datei}: Anweisung {a['mutator']} unbekannt")
                yield f"KoSIT {datei} Anweisung {nr + 1} {a['mutator']} {(wert or '').strip()}", etree.tostring(neu), soll


def ebenen(pfad):
    """Elementnamen je Ebene, ohne Bedingungen: *[self::ram:ID or self::ram:GlobalID] -> {ID, GlobalID}."""
    pfad = re.sub(r"\*\[(self::[^\]]*)\]", lambda m: "+".join(re.findall(r"self::\w+:(\w+)", m[1])), pfad)
    while "[" in pfad:
        pfad = re.sub(r"\[[^\[\]]*\]", "", pfad)
    return [set(re.sub(r"\w+:", "", teil).split("+")) for teil in pfad.strip("/").split("/")]


def daneben(bericht, codes, felder):
    """Codes, bei denen keines unserer Felder an, über, unter oder direkt neben der gemeldeten Stelle liegt."""
    falsch = set()
    for m in etree.parse(bericht, etree.XMLParser(huge_tree=True)).iter("{*}failed-assert", "{*}successful-report"):
        ort = re.findall(r"/(?:Q\{[^}]*\}|\*:)(\w+)", m.get("location"))
        code = codes.get(m.get("id"), {})
        if code.get("status") in (None, "technical") or m.get("id") in UEBERALL or FREMD.search("/".join(ort)):
            continue
        pfade = [ebenen(p) for f in code["fields"] for p in (felder[f][SYNTAX[ort[0]]] or "").split(" | ") if p]
        if not any(all(o in p for o, p in zip(ort, pfad)) or len(ort) > 2 and all(o in p for o, p in zip(ort[:-1], pfad)) for pfad in pfade):
            falsch.add(f"{m.get('id')} an {'/'.join(ort)}")
    return falsch


def pruefen(arbeit, fassung, alle):
    alle = [f for f in alle if syntax(f[1])]
    with tempfile.TemporaryDirectory() as tmp:
        ergebnis = validieren(arbeit, {f"{i:05d}": xml for i, (_, xml, _) in enumerate(alle)}, tmp, (fassung,))
        abbruch = [alle[int(n)][0] for n, e in ergebnis.items() if e[fassung] is None]
        liste = "\n".join(os.path.join(tmp, fassung, f"{i:05d}.xml") for i in range(len(alle))).encode()
        js, php = (subprocess.run(b, input=liste, capture_output=True, check=True, cwd=os.path.join(HIER, "..", "tests")).stdout
                   for b in (["node", "vergleich.js"], ["php", "vergleich.php"]))
        with open(os.path.join(HIER, "..", "daten", "fehlercodes.json"), encoding="utf-8") as f:
            daten = json.load(f)
        falsch = set().union(*(daneben(b, daten["codes"], daten["fields"]) for n, b in zip(ergebnis, liste.decode().split("\n")) if ergebnis[n][fassung] is not None))
    maengel = ([] if js == php else ["JavaScript und PHP ungleich"]) + [f"amtliche Prüfung abgestürzt: {f}" for f in abbruch] + [f"Feld passt nicht zur Fundstelle: {f}" for f in sorted(falsch)]
    for (quelle, _, soll), zeile in zip(alle, js.splitlines()):
        ist = {m["code"]: m["level"] for m in json.loads(zeile)[1]["messages"]}
        maengel += [f"{quelle}: {c} erwartet {stufen}, gemeldet {ist.get(c)}" for c, stufen in soll.items() if ist.get(c) not in stufen]
    print("\n".join(maengel))
    codes = {c for _, _, soll in alle for c in soll}
    schlecht = sum(1 for _, _, soll in alle if any(s != NICHT for s in soll.values()))
    print(f"{fassung}: {len(alle)} amtliche Fälle zu {len(codes)} Codes, {schlecht} davon mit erwarteter Meldung: {len(maengel)} Mängel")
    return maengel or not alle


def main():
    arbeit = sys.argv[1]
    quellen = os.path.join(arbeit, "quellen")
    schlecht = [pruefen(arbeit, "cen", faelle_cen(os.path.join(quellen, "eInvoicing-EN16931", "test"))),
                pruefen(arbeit, "xr", faelle_kosit(os.path.join(quellen, "xrechnung-schematron", "test", "instances")))]
    sys.exit(1 if any(schlecht) else 0)


main()
