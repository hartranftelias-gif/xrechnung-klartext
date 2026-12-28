#!/usr/bin/env python3
"""Prüft jeden Feldpfad aus daten/felder.json an offiziellen Beispielrechnungen.

Aufruf: python3 -I werkzeuge/felder_pruefen.py daten/felder.json <rechnung.xml|ordner> … [--zeigen]
Ein Pfad gilt als bestätigt, wenn er gültiges XPath 1.0 ist und in mindestens
einer Rechnung etwas findet. --zeigen gibt je Feld den ersten gefundenen Wert aus.
"""
import json
import os
import sys
from lxml import etree

NS = {
    "ubl": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cn": "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
    "qdt": "urn:un:unece:uncefact:data:standard:QualifiedDataType:100",
}
WURZEL = {"CrossIndustryInvoice": "cii", "Invoice": "ubl", "CreditNote": "ublCreditNote"}


def main():
    zeigen = "--zeigen" in sys.argv
    pfade = [a for a in sys.argv[1:] if a != "--zeigen"]
    with open(pfade[0], encoding="utf-8") as f:
        felder = json.load(f)
    dateien = []
    for p in pfade[1:]:
        dateien += [p] if os.path.isfile(p) else sorted(os.path.join(o, d) for o, _, ds in os.walk(p) for d in ds if d.endswith(".xml"))
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    baeume = {"cii": [], "ubl": [], "ublCreditNote": []}
    for d in dateien:
        t = etree.parse(d, parser)
        art = WURZEL.get(etree.QName(t.getroot()).localname)
        if art:
            baeume[art].append(t)
    print("Rechnungen:", {k: len(v) for k, v in baeume.items()})
    offen = {}
    for bt, f in felder.items():
        werte = []
        for art in baeume:
            if f[art] is None:
                werte.append("–")
                continue
            ausdruck = etree.XPath(f[art], namespaces=NS)  # ungültiges XPath bricht hier ab
            wert = None
            for t in baeume[art]:
                treffer = ausdruck(t)
                if treffer:
                    x = treffer[0]
                    wert = str(x) if isinstance(x, str) else " ".join("".join(x.itertext()).split()) or "(Gruppe)"
                    break
            if wert is None:
                offen.setdefault(art, []).append(bt)
            werte.append(wert)
        if zeigen:
            print(bt, f["de"], "|", " | ".join(str(w)[:32] for w in werte))
    for art, liste in offen.items():
        print("nicht in den Beispielen gefunden", art, len(liste), " ".join(liste))
    print(len(felder), "Felder,", sum(map(len, offen.values())), "Pfade ohne Beleg")


if __name__ == "__main__":
    main()
