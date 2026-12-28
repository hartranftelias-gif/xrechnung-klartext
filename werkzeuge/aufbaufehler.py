#!/usr/bin/env python3
"""Belegt die Erklärungen zu Aufbaufehlern mit absichtlich kaputten Rechnungen am KoSIT-Validator.

Aufruf: python3 -I werkzeuge/aufbaufehler.py <validator.jar> <scenarios.xml> <konfiguration>
Der Validator und seine Konfiguration kommen von der KoSIT (github.com/itplr-kosit). Die Umgebungs-
variable JAVA nennt bei Bedarf ein anderes Java, die Vorschau 2.0 braucht mindestens Version 25.

Jede Rechnung ändert die fehlerfreie Testrechnung an genau einer Stelle. Ein Fall gilt als belegt, wenn
- der Validator die unveränderte Rechnung annimmt,
- er bei der geänderten genau die erwartete Regel meldet und
- JavaScript und PHP dafür dieselbe Erklärung liefern, mit der richtigen Stelle.
Außerdem: Die Beispielwerte aus den Erklärungen besteht die Schemaprüfung. Ein zweiter Fehler
erscheint erst, wenn der Aufbau stimmt (Validator 1.x). Und was in einer Syntax als ungeprüft gilt,
kann dort laut Schema wirklich nicht vorkommen.
Ergebnis mit Validator 1.x: daten/nachweise-aufbau.json. Mit 2.0 wird nur geprüft.
"""
import collections
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

from lxml import etree

PAKET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XS = "{http://www.w3.org/2001/XMLSchema}"
XSI = ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
KENNUNG = "urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"

# Erweiterungen von UBL für Signaturen. Nur dort stehen manche Datentypen.
ERWEITERUNG = ('<ext:UBLExtensions xmlns:ext="urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2"><ext:UBLExtension>'
               r'<ext:ExtensionContent>%s</ext:ExtensionContent></ext:UBLExtension></ext:UBLExtensions>\g<0>')
SERIENNUMMER = ERWEITERUNG % ('<ds:X509Data xmlns:ds="http://www.w3.org/2000/09/xmldsig#"><ds:X509IssuerSerial><ds:X509IssuerName>CN=Test</ds:X509IssuerName>'
                              "<ds:X509SerialNumber%s>%s</ds:X509SerialNumber></ds:X509IssuerSerial></ds:X509Data>")
KENNZEICHEN = ERWEITERUNG % ('<xades:ObjectIdentifier xmlns:xades="http://uri.etsi.org/01903/v1.3.2#">'
                             '<xades:Identifier Qualifier="%s">urn:x</xades:Identifier></xades:ObjectIdentifier>')
GEWICHT = r'\g<0><ram:RelatedSupplyChainConsignment><ram:GrossWeightMeasure unitCode="%s">1</ram:GrossWeightMeasure></ram:RelatedSupplyChainConsignment>'
UBL_ANFANG = "<cbc:CustomizationID>"
CII_BETRAG, UBL_BETRAG = r"(<ram:GrandTotalAmount>)[^<]*", r"(<cbc:PayableAmount[^>]*>)[^<]*"
CII_WURZEL, UBL_WURZEL = "<rsm:CrossIndustryInvoice", "<Invoice"

# verletzte Regel, Syntax, was geändert ist, Muster, Ersatz, genannte Stelle
FAELLE = [
    ("cvc-complex-type.2.4.a", "cii", "unbekanntes Element", "<ram:TypeCode>", r"<ram:Quatsch/>\g<0>", "„Quatsch“ (dort erwartet: „Name“, „TypeCode“ oder „IssueDateTime“)"),
    ("cvc-complex-type.2.4.a", "ubl", "unbekanntes Element", "<cbc:IssueDate>", r"<cbc:Quatsch/>\g<0>", "„Quatsch“ (dort erwartet: „CopyIndicator“, „UUID“ oder „IssueDate“)"),
    ("cvc-complex-type.2.4.a", "cii", "Reihenfolge vertauscht", r"(<ram:ID>1234567</ram:ID>)\s*(<ram:TypeCode>380</ram:TypeCode>)", r"\2\1", "„TypeCode“ (dort erwartet: „ID“)"),
    ("cvc-complex-type.2.4.a", "ubl", "Reihenfolge vertauscht", r"(<cbc:ID>1234567</cbc:ID>)\s*(<cbc:IssueDate>[^<]*</cbc:IssueDate>)", r"\2\1", "„IssueDate“ (dort erwartet: „ProfileExecutionID“ oder „ID“)"),
    ("cvc-complex-type.2.4.a", "cii", "Element doppelt", "<ram:TypeCode>380</ram:TypeCode>", r"\g<0>\g<0>", "„TypeCode“ (dort erwartet: „IssueDateTime“)"),
    ("cvc-complex-type.2.4.a", "ubl", "Element doppelt", "<cbc:CustomizationID>[^<]*</cbc:CustomizationID>", r"\g<0>\g<0>", "„CustomizationID“ (dort erwartet: „ProfileID“, „ProfileExecutionID“ oder „ID“)"),
    ("cvc-complex-type.2.4.a", "ubl", "vorgeschriebenes Element davor fehlt", "<cbc:ID>1234567</cbc:ID>", "", "„IssueDate“ (dort erwartet: „ProfileExecutionID“ oder „ID“)"),
    ("cvc-complex-type.2.4.b", "cii", "vorgeschriebenes Element am Ende fehlt", "(?s)<rsm:SupplyChainTradeTransaction>.*</rsm:SupplyChainTradeTransaction>", "", "„rsm:CrossIndustryInvoice“ (dort erwartet: „SupplyChainTradeTransaction“)"),
    ("cvc-complex-type.2.4.b", "ubl", "vorgeschriebenes Element am Ende fehlt", "<cbc:PayableAmount[^>]*>[^<]*</cbc:PayableAmount>", "", "„cac:LegalMonetaryTotal“ (dort erwartet: „PayableRoundingAmount“ oder „PayableAmount“)"),
    ("cvc-complex-type.2.4.d", "cii", "Element doppelt, danach darf nichts mehr folgen", "<udt:DateTimeString[^>]*>[^<]*</udt:DateTimeString>", r"\g<0>\g<0>", "„udt:DateTimeString“"),
    ("cvc-complex-type.2.4.d", "ubl", "Element doppelt, danach darf nichts mehr folgen", "<cbc:IdentificationCode>DE</cbc:IdentificationCode>", r"\g<0><cbc:Name>D</cbc:Name><cbc:Name>D</cbc:Name>", "„cbc:Name“"),
    ("cvc-datatype-valid.1.2.1", "cii", "Zahl mit Komma", CII_BETRAG, r"\g<1>5.645,06", "„ram:GrandTotalAmount“"),
    ("cvc-datatype-valid.1.2.1", "ubl", "Zahl mit Komma", UBL_BETRAG, r"\g<1>5.645,06", "„cbc:PayableAmount“"),
    ("cvc-datatype-valid.1.2.1", "cii", "Zahl mit Tausendertrennzeichen", CII_BETRAG, r"\g<1>5,645.06", "„ram:GrandTotalAmount“"),
    ("cvc-datatype-valid.1.2.1", "ubl", "Zahl mit Tausendertrennzeichen", UBL_BETRAG, r"\g<1>5,645.06", "„cbc:PayableAmount“"),
    ("cvc-datatype-valid.1.2.1", "cii", "Zahl mit Währung", CII_BETRAG, r"\g<1>5645.06 EUR", "„ram:GrandTotalAmount“"),
    ("cvc-datatype-valid.1.2.1", "ubl", "Zahl mit Währung", UBL_BETRAG, r"\g<1>5645.06 EUR", "„cbc:PayableAmount“"),
    ("cvc-datatype-valid.1.2.1", "cii", "Zahl leer", CII_BETRAG, r"\1", "„ram:GrandTotalAmount“"),
    ("cvc-datatype-valid.1.2.1", "ubl", "Zahl leer", UBL_BETRAG, r"\1", "„cbc:PayableAmount“"),
    ("cvc-datatype-valid.1.2.1", "cii", "Datum mit Punkten, im falschen Element", "<udt:DateTimeString[^>]*>[^<]*</udt:DateTimeString>", "<udt:DateTime>28.12.2026</udt:DateTime>", "„udt:DateTime“"),
    ("cvc-datatype-valid.1.2.1", "ubl", "Datum mit Punkten", "(<cbc:IssueDate>)[^<]*", r"\g<1>28.12.2026", "„cbc:IssueDate“"),
    ("cvc-datatype-valid.1.2.1", "ubl", "Datum ohne Bindestriche", "(<cbc:IssueDate>)[^<]*", r"\g<1>20261228", "„cbc:IssueDate“"),
    ("cvc-datatype-valid.1.2.1", "cii", "nein statt false", "<udt:Indicator>false", "<udt:Indicator>nein", "„udt:Indicator“"),
    ("cvc-datatype-valid.1.2.1", "ubl", "nein statt false", "<cbc:ChargeIndicator>false", "<cbc:ChargeIndicator>nein", "„cbc:ChargeIndicator“"),
    ("cvc-complex-type.2.2", "cii", "falscher Wert", CII_BETRAG, r"\g<1>viel", "„ram:GrandTotalAmount“"),
    ("cvc-complex-type.2.2", "ubl", "falscher Wert", UBL_BETRAG, r"\g<1>viel", "„cbc:PayableAmount“"),
    ("cvc-complex-type.2.2", "cii", "Element in einem Wert", "<ram:ID>1234567", r"\g<0><b/>", "„ram:ID“"),
    ("cvc-complex-type.2.2", "ubl", "Element in einem Wert", "<cbc:ID>1234567", r"\g<0><b/>", "„cbc:ID“"),
    ("cvc-type.3.1.2", "cii", "Element in einem Wert", "<udt:Indicator>false", r"\g<0><b/>", "„udt:Indicator“"),
    ("cvc-type.3.1.2", "ubl", "Element in einem Wert (nur in Signaturen)", UBL_ANFANG, SERIENNUMMER % ("", "1<b/>"), "„ds:X509SerialNumber“"),
    ("cvc-type.3.1.3", "cii", "falscher Wert", "<udt:Indicator>false", "<udt:Indicator>nein", "„udt:Indicator“"),
    ("cvc-type.3.1.3", "ubl", "falscher Wert (nur in Signaturen)", UBL_ANFANG, SERIENNUMMER % ("", "abc"), "„ds:X509SerialNumber“"),
    ("cvc-enumeration-valid", "ubl", "Wert nicht in der Liste (nur in Signaturen)", UBL_ANFANG, KENNZEICHEN % "Quatsch", "„xades:Identifier“ (Attribut „Qualifier“)"),
    ("cvc-pattern-valid", "ubl", "Sprache de_DE statt de-DE", "<cbc:Note>", '<cbc:Note languageID="de_DE">', "„cbc:Note“ (Attribut „languageID“)"),
    ("cvc-minLength-valid", "cii", "leere Einheit beim Gewicht", "<ram:ApplicableHeaderTradeDelivery>", GEWICHT % "", "„ram:GrossWeightMeasure“ (Attribut „unitCode“)"),
    ("cvc-maxLength-valid", "cii", "zu lange Einheit beim Gewicht", "<ram:ApplicableHeaderTradeDelivery>", GEWICHT % "KILO", "„ram:GrossWeightMeasure“ (Attribut „unitCode“)"),
    ("cvc-attribute.3", "cii", "ungültiger Wert im Attribut", "<ram:ID>1234567", '<ram:ID schemeURI="http://[::">1234567', "„ram:ID“ (Attribut „schemeURI“)"),
    ("cvc-attribute.3", "ubl", "ungültiger Wert im Attribut", "<cbc:Note>", '<cbc:Note languageID="deutsche Sprache">', "„cbc:Note“ (Attribut „languageID“)"),
    ("cvc-complex-type.3.1", "cii", "anderer Wert als vorgegeben", "<ram:TypeCode>380", '<ram:TypeCode listID="UNTDID 1001">380', "„ram:TypeCode“ (Attribut „listID“)"),
    ("cvc-complex-type.3.2.2", "cii", "unbekanntes Attribut", "<ram:ID>1234567", '<ram:ID quatsch="x">1234567', "„ram:ID“ (Attribut „quatsch“)"),
    ("cvc-complex-type.3.2.2", "ubl", "unbekanntes Attribut", "<cbc:ID>1234567", '<cbc:ID quatsch="x">1234567', "„cbc:ID“ (Attribut „quatsch“)"),
    ("cvc-type.3.1.1", "cii", "unbekanntes Attribut", "<udt:Indicator>", '<udt:Indicator quatsch="x">', "„udt:Indicator“ (Attribut „quatsch“)"),
    ("cvc-type.3.1.1", "ubl", "unbekanntes Attribut (nur in Signaturen)", UBL_ANFANG, SERIENNUMMER % (' quatsch="x"', "1"), "„ds:X509SerialNumber“ (Attribut „quatsch“)"),
    ("cvc-elt.3.1", "cii", "Attribut xsi:nil", "<ram:ID>1234567", f'<ram:ID{XSI} xsi:nil="true">1234567', "„ram:ID“ (Attribut „nil“)"),
    ("cvc-elt.3.1", "ubl", "Attribut xsi:nil", "<cbc:ID>1234567", f'<cbc:ID{XSI} xsi:nil="true">1234567', "„cbc:ID“ (Attribut „nil“)"),
    ("cvc-complex-type.4", "ubl", "Betrag ohne Währung", "<cbc:PayableAmount[^>]*>", "<cbc:PayableAmount>", "„cbc:PayableAmount“ (Attribut „currencyID“)"),
    ("cvc-complex-type.4", "ubl", "Anhang ohne Dateityp", "(<cbc:EmbeddedDocumentBinaryObject[^>]*) mimeCode=\"[^\"]*\"", r"\1", "„cbc:EmbeddedDocumentBinaryObject“ (Attribut „mimeCode“)"),
    # Regeln ohne eigene Erklärung bekommen die allgemeine.
    ("cvc-complex-type.2.3", "cii", "Text zwischen Elementen", "<rsm:ExchangedDocument>", r"\g<0>Text", "„rsm:ExchangedDocument“"),
    ("cvc-complex-type.2.3", "ubl", "Text zwischen Elementen", "<cac:InvoicePeriod>", r"\g<0>Text", "„cac:InvoicePeriod“"),
    ("cvc-elt.4.2", "cii", "unbekannter Typ", "<ram:ID>1234567", f'<ram:ID{XSI} xsi:type="Quatsch">1234567', "„ram:ID“"),
    ("cvc-elt.4.2", "ubl", "unbekannter Typ", "<cbc:ID>1234567", f'<cbc:ID{XSI} xsi:type="Quatsch">1234567', "„cbc:ID“"),
    # Kein gültiges XML
    ("not-wellformed", "cii", "Datei abgeschnitten", "(?s)</ram:ApplicableHeaderTradeSettlement>.*", "", ""),
    ("not-wellformed", "ubl", "Datei abgeschnitten", "(?s)</cac:LegalMonetaryTotal>.*", "", ""),
    ("not-wellformed", "cii", "& nicht maskiert", "<ram:TypeCode>", r"<ram:Name>Müller & Söhne</ram:Name>\g<0>", ""),
    ("not-wellformed", "ubl", "& nicht maskiert", "(<cbc:Note>)", r"\1Müller & Söhne", ""),
    ("not-wellformed", "cii", "Element nicht geschlossen", "</ram:TypeCode>", "", ""),
    ("not-wellformed", "ubl", "Element nicht geschlossen", "</cbc:IssueDate>", "", ""),
    # Kein Szenario passt
    ("no-scenario-matched", "cii", "Kennung einer alten XRechnung", "xrechnung_3.0", "xrechnung_2.3", ""),
    ("no-scenario-matched", "ubl", "Kennung einer alten XRechnung", "xrechnung_3.0", "xrechnung_2.3", ""),
    ("no-scenario-matched", "cii", "Leerzeichen hinter der Kennung", KENNUNG, KENNUNG + " ", ""),
    ("no-scenario-matched", "ubl", "Leerzeichen hinter der Kennung", KENNUNG, KENNUNG + " ", ""),
    ("no-scenario-matched", "cii", "Kennung fehlt", "(?s)<ram:GuidelineSpecifiedDocumentContextParameter>.*?</ram:GuidelineSpecifiedDocumentContextParameter>", "", ""),
    ("no-scenario-matched", "ubl", "Kennung fehlt", "<cbc:CustomizationID>[^<]*</cbc:CustomizationID>", "", ""),
    ("no-scenario-matched", "cii", "keine CII-Rechnung", "CrossIndustryInvoice:100", "CrossIndustryInvoice:12", ""),
    ("no-scenario-matched", "ubl", "keine UBL-Rechnung", "xsd:Invoice-2", "xsd:Order-2", ""),
]
# Beispielwerte aus den Erklärungen: Damit muss der Aufbau stimmen.
RICHTIG = [
    ("cii", "Zahl 1234.56", CII_BETRAG, r"\g<1>1234.56"), ("ubl", "Zahl 1234.56", UBL_BETRAG, r"\g<1>1234.56"),
    ("cii", "Datum 20261228", '(<udt:DateTimeString format="102">)[^<]*', r"\g<1>20261228"), ("ubl", "Datum 2026-12-28", "(<cbc:IssueDate>)[^<]*", r"\g<1>2026-12-28"),
    ("cii", "true", "<udt:Indicator>false", "<udt:Indicator>true"), ("ubl", "true", "<cbc:ChargeIndicator>false", "<cbc:ChargeIndicator>true"),
    ("ubl", "Sprache de", "<cbc:Note>", '<cbc:Note languageID="de">'), ("ubl", "Sprache de-DE", "<cbc:Note>", '<cbc:Note languageID="de-DE">'),
    ("ubl", "Währung EUR", "<cbc:PayableAmount[^>]*>", '<cbc:PayableAmount currencyID="EUR">'),
    ("ubl", "Dateityp PDF", "(<cbc:EmbeddedDocumentBinaryObject[^>]*) mimeCode=\"[^\"]*\"", r'\1 mimeCode="application/pdf"'),
    ("cii", "vorgegebener Wert 1001", "<ram:TypeCode>380", '<ram:TypeCode listID="1001">380'),
    ("cii", "Einheit KGM", "<ram:ApplicableHeaderTradeDelivery>", GEWICHT % "KGM"),
]
# Kann laut Schema in dieser Syntax nicht vorkommen: Regel, Syntax, Grund, Elemente im Schema, die es dafür geben müsste
UNGEPRUEFT = [
    ("cvc-complex-type.4", "cii", "Das Schema von CII schreibt kein Attribut vor.", "attribute[@use='required']"),
    ("cvc-enumeration-valid", "cii", "Das Schema von CII enthält keine Werteliste.", "enumeration"),
    ("cvc-pattern-valid", "cii", "Das Schema von CII enthält kein Muster.", "pattern | //xs:*[contains(@type, ':language') or contains(@base, ':language')]"),
    ("cvc-minLength-valid", "ubl", "Das Schema von UBL enthält keine Mindestlänge.", "minLength"),
    ("cvc-maxLength-valid", "ubl", "Das Schema von UBL enthält keine Höchstlänge.", "maxLength"),
    ("cvc-complex-type.3.1", "ubl", "Das Schema von UBL gibt keinen Attributwert vor.", "attribute[@fixed]"),
]


def bauen(syntax, muster, ersatz):
    with open(os.path.join(PAKET, "testrechnungen", syntax, "fehlerfrei-standard.xml"), encoding="utf-8") as f:
        neu, anzahl = re.subn(muster, ersatz, f.read(), count=1)
    if anzahl != 1:
        sys.exit(f"{syntax}: {muster} nicht gefunden")
    return neu


def gemeldet(datei):
    """Verletzte Regeln laut Prüfbericht in ihrer Reihenfolge, unabhängig vom Paket gelesen, und die Fassung des Validators"""
    baum = etree.parse(datei, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))
    regeln = ["no-scenario-matched"] if baum.xpath("//*[local-name()='noScenarioMatched']") else []
    for m in baum.iter("{*}message", "{*}detection"):
        code, schritt = m.get("code"), m.get("id") or ""
        cvc = re.match(r"\s*(cvc-[\w.-]+?) ?:", m.xpath("string()"))
        if code == "generic-error":
            code = "not-wellformed" if schritt.startswith("val-xml") else "schema-violation"
        if code and code != "scenario-matched":
            regeln.append(cvc.group(1) if code == "schema-violation" and cvc else code)
    if "not-wellformed" in regeln:  # Ohne lesbares XML kann auch kein Szenario passen.
        regeln = [r for r in regeln if r != "no-scenario-matched"]
    name = baum.xpath("string(//*[local-name()='engine']/*[local-name()='name'])") or "KoSIT Validator " + baum.xpath("string(//*[local-name()='validator']/@version)")
    return list(dict.fromkeys(regeln)), name


def ist_aufbau(regel):
    return regel.startswith("cvc-") or regel in ("schema-violation", "not-wellformed", "no-scenario-matched")


def main():
    jar, szenarien, konfiguration = map(os.path.abspath, sys.argv[1:4])
    fehler = []
    for regel, syntax, _, muster in UNGEPRUEFT:
        schemas = glob.glob(os.path.join(konfiguration, "resources", syntax, "**", "*.xsd"), recursive=True)
        treffer = [d for d in schemas if etree.parse(d, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)).xpath("//xs:" + muster, namespaces={"xs": XS[1:-1]})]
        if treffer or not schemas:
            fehler.append(f"{regel} kann in {syntax} doch vorkommen: {treffer[:2]}")

    rechnungen = {f"{s}-gut": bauen(s, "^", "") for s in ("cii", "ubl")}
    rechnungen.update({f"fall-{i}": bauen(s, muster, ersatz) for i, (_, s, _, muster, ersatz, _) in enumerate(FAELLE)})
    rechnungen.update({f"richtig-{i}": bauen(s, muster, ersatz) for i, (s, _, muster, ersatz) in enumerate(RICHTIG)})
    ohne = bauen("ubl", "<cbc:BuyerReference>[^<]*</cbc:BuyerReference>", "")
    rechnungen["folge-nachher"], rechnungen["folge-vorher"] = ohne, ohne.replace("<cbc:IssueDate>", "<cbc:Quatsch/><cbc:IssueDate>", 1)

    with tempfile.TemporaryDirectory() as tmp:
        ein, aus = os.path.join(tmp, "ein"), os.path.join(tmp, "aus")
        os.mkdir(ein)
        for name, text in rechnungen.items():
            with open(os.path.join(ein, name + ".xml"), "w", encoding="utf-8") as f:
                f.write(text)
        befehl = [os.environ.get("JAVA", "java"), "-Duser.language=en", "-jar", jar, "-s", szenarien, "-r", konfiguration, "-o", aus]
        lauf = subprocess.run(befehl + sorted(glob.glob(os.path.join(ein, "*.xml"))), capture_output=True, check=False)
        berichte = {name: os.path.join(aus, name + "-report.xml") for name in rechnungen}
        if not all(map(os.path.isfile, berichte.values())):
            sys.exit(f"Der Validator hat nicht alle Berichte geschrieben: {lauf.stderr.decode(errors='replace')[-2000:]}")
        soll = {name: gemeldet(datei) for name, datei in berichte.items()}
        zeilen = [subprocess.run([programm, "vergleich." + endung], input="\n".join(berichte.values()).encode(), capture_output=True, check=True,
                                 cwd=os.path.join(PAKET, "tests")).stdout for programm, endung in (("node", "js"), ("php", "php"))]
    if zeilen[0] != zeilen[1]:
        fehler.append("JavaScript und PHP ungleich")
    ergebnis = {name: json.loads(zeile)[1] for name, zeile in zip(berichte, zeilen[0].splitlines())}

    fassung = soll["ubl-gut"][1]
    alt = " 1." in fassung
    for name in ["cii-gut", "ubl-gut"] + [f"richtig-{i}" for i in range(len(RICHTIG))]:
        if any(map(ist_aufbau, soll[name][0])) or ergebnis[name]["format"] != "svrl":
            fehler.append(f"{name}: Aufbau soll stimmen, gemeldet {soll[name][0]}")
    with open(os.path.join(PAKET, "daten", "aufbaufehler.json"), encoding="utf-8") as f:
        erklaert = json.load(f)
    belegt = collections.defaultdict(dict)
    for i, (regel, syntax, aenderung, _, _, stelle) in enumerate(FAELLE):
        regeln, e = soll[f"fall-{i}"][0], ergebnis[f"fall-{i}"]
        if regel not in regeln:
            fehler.append(f"{regel} {syntax}: {aenderung}: gemeldet {regeln}")
        # Die Erklärung muss wörtlich die aus daten/aufbaufehler.json sein.
        x = erklaert["reasons"].get(regel) or erklaert["codes"].get(regel, "schema-violation")
        x = erklaert["codes"][x] if isinstance(x, str) else x
        passend = [m for m in e["messages"] + [e["reason"] or {}] if m.get("original") == regel and m["status"] == "schema"]
        text = x["de"]["missing"] + (f" Betroffen: {stelle}." if stelle else "")
        if len(passend) != 1 or passend[0]["missing"] != text or passend[0]["fix"][:len(x["de"]["fix"])] != x["de"]["fix"]:
            fehler.append(f"{regel} {syntax}: {aenderung}: falsche Ausgabe {[m['missing'] for m in passend]}")
        if alt and not all(map(ist_aufbau, regeln)):
            fehler.append(f"{regel} {syntax}: {aenderung}: auch andere Regeln gemeldet {regeln}")
        belegt[regel if regel in {**erklaert["codes"], **erklaert["reasons"]} else "schema-violation"].setdefault(syntax.upper(), []).append(
            {"geändert": aenderung, "gemeldet": [r for r in regeln if ist_aufbau(r)]})
    for regel, syntax, grund, _ in UNGEPRUEFT:
        belegt[regel][syntax.upper()] = {"ungeprüft": grund}
    vorher, nachher = soll["folge-vorher"][0], soll["folge-nachher"][0]
    if "cvc-complex-type.2.4.a" not in vorher or ("BR-DE-15" in vorher) == alt or "BR-DE-15" not in nachher:
        fehler.append(f"Folgefehler: vorher {vorher}, nachher {nachher}")

    offen = [f"{c} {s}" for c in list(erklaert["codes"]) + ["no-scenario-matched"] for s in ("CII", "UBL") if s not in belegt[c]]
    if offen:
        fehler.append(f"weder belegt noch als ungeprüft markiert: {offen}")
    print(f"{fassung}: {len(FAELLE)} kaputte Rechnungen, {len(RICHTIG) + 2} mit richtigem Aufbau, {len(belegt)} Erklärungen, {len(UNGEPRUEFT)} davon nur in einer Syntax möglich, {len(fehler)} Fehler")
    for f in fehler:
        print("  prüfen:", f)
    if fehler:
        sys.exit(1)
    if alt:
        with open(os.path.join(konfiguration, "CHANGELOG.md"), encoding="utf-8") as f:
            stand = re.search(r"^## (\d{4}-\d\d-\d\d)", f.read(), re.M).group(1)
        with open(os.path.join(PAKET, "daten", "nachweise-aufbau.json"), "w", encoding="utf-8") as f:
            daten = {"geprüft mit": f"{fassung}, Konfiguration {stand}", **{c: dict(sorted(belegt[c].items())) for c in sorted(belegt)}}
            f.write("{\n" + ",\n".join(f" {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in daten.items()) + "\n}\n")


main()
