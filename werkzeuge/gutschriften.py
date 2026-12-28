#!/usr/bin/env python3
"""Prüft alle UBL-Testrechnungen noch einmal als UBL-Gutschrift (CreditNote).

Aufruf: python3 -I werkzeuge/gutschriften.py <arbeitsverzeichnis>
Jede Testrechnung wird umgebaut und amtlich geprüft. Es müssen dieselben Codes
erscheinen wie bei der Rechnung. Ausnahmen stehen mit Grund in AUSNAHMEN.
Endet mit Fehler, wenn sonst etwas abweicht.
"""
import json
import os
import sys
import tempfile

from lxml import etree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validieren import validieren  # noqa: E402

PAKET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAC = "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}"
CBC = "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}"
CN = "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"
PARSER = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=True)

NUR_RECHNUNG = {f"BR-DEX-{n:02}" for n in (2, 3, 10, 11, 12, 13, 14)} | {"UBL-CR-646"}  # gelten nur für Invoice
AUSNAHMEN = {  # Testrechnung: Code, der bei der Gutschrift zusätzlich erscheint
    "BR-DE-17": {"BR-CL-01"},  # Code 386 ist in CreditNote nicht zulässig
    "BR-DE-26": {"BR-CL-01"},  # Code 384 ist in CreditNote nicht zulässig
}


def gutschrift(rechnung):
    """Baut eine UBL-Rechnung in eine Gutschrift mit demselben Inhalt um."""
    neu = etree.Element("{%s}CreditNote" % CN, nsmap={None: CN, "cac": CAC[1:-1], "cbc": CBC[1:-1]})
    neu.extend(list(rechnung.getroot()))
    for alt, name in ((CAC + "InvoiceLine", "CreditNoteLine"), (CAC + "SubInvoiceLine", "SubCreditNoteLine"), (CBC + "InvoicedQuantity", "CreditedQuantity")):
        for e in list(neu.iter(alt)):
            e.tag = alt[:alt.index("}") + 1] + name
    for e in neu.findall(CBC + "InvoiceTypeCode"):
        e.tag = CBC + "CreditNoteTypeCode"
        if e.text == "380":
            e.text = "381"
    faellig, zahlung = neu.find(CBC + "DueDate"), neu.find(CAC + "PaymentMeans")
    if faellig is not None:  # steht in der Gutschrift bei den Zahlungsangaben
        neu.remove(faellig)
        if zahlung is not None:
            faellig.tag = CBC + "PaymentDueDate"
            zahlung.insert(1, faellig)
    projekt = neu.find(CAC + "ProjectReference")
    if projekt is not None:  # steht in der Gutschrift als Dokument mit Code 50
        neu.remove(projekt)
        dokument = etree.Element(CAC + "AdditionalDocumentReference")
        dokument.append(projekt.find(CBC + "ID"))
        etree.SubElement(dokument, CBC + "DocumentTypeCode").text = "50"
        neu.insert(list(neu).index(neu.find(CAC + "AccountingSupplierParty")), dokument)
    return etree.ElementTree(neu)


def main():
    arbeit = os.path.abspath(sys.argv[1])
    ordner = os.path.join(PAKET, "testrechnungen", "ubl")
    with open(os.path.join(PAKET, "daten", "nachweise.json"), encoding="utf-8") as f:
        nachweise = json.load(f)
    rechnungen, vorlagen = {}, {}
    for d in sorted(os.listdir(ordner)):
        code = d[:-4]
        # Codes älterer Fassungen melden die aktuellen Regeln nicht mehr
        if code.startswith("fehlerfrei-") or nachweise[code]["UBL"]["fassung"] == "aktuell":
            baum = etree.parse(os.path.join(ordner, d), PARSER)
            vorlagen[code] = etree.tostring(baum, xml_declaration=True, encoding="UTF-8")
            rechnungen[code] = etree.tostring(gutschrift(baum), xml_declaration=True, encoding="UTF-8")
    with tempfile.TemporaryDirectory() as tmp:
        als_rechnung = validieren(arbeit, vorlagen, os.path.join(tmp, "a"))
        als_gutschrift = validieren(arbeit, rechnungen, os.path.join(tmp, "b"))
    codes = lambda e: None if None in e.values() else set().union(*e.values())
    fehler = 0
    for name in rechnungen:
        vorher, nachher = codes(als_rechnung[name]), codes(als_gutschrift[name])
        soll = None if vorher is None else (vorher - NUR_RECHNUNG) | AUSNAHMEN.get(name, set())
        if nachher is None or nachher != soll:
            fehler += 1
            print(f"ABWEICHUNG {name}: Gutschrift {'Abbruch' if nachher is None else sorted(nachher)}, erwartet {'Abbruch' if soll is None else sorted(soll)}")
    print(f"{len(rechnungen)} Gutschriften geprüft, {fehler} abweichend")
    if fehler:
        sys.exit(1)


if __name__ == "__main__":
    main()
