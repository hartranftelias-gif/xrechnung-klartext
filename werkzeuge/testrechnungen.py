#!/usr/bin/env python3
"""Baut für jede erklärte Regel eine fehlerhafte Testrechnung und prüft sie amtlich.

Aufruf: python3 -I werkzeuge/testrechnungen.py <arbeitsverzeichnis> [CODE …]
Grundlage sind zwei Testrechnungen aus dem KoSIT-Repo (test/instances), auf eine
Position gekürzt und fehlerfrei gemacht. Jede Testrechnung ändert daran genau das,
was die Regel verlangt. Ein Code gilt als belegt, wenn
- die unveränderte Fassung ihn nicht auslöst und
- die geänderte Fassung ihn auslöst, geprüft mit den amtlichen Regeln.
Manche Regeln schlagen wegen ihres Prüfausdrucks nie an. Auch das wird mit einer
Testrechnung nachgestellt und mit dem Grund festgehalten.
Ergebnis: testrechnungen/{cii,ubl}/<CODE>.xml und daten/nachweise.json.
"""
import copy
import json
import os
import re
import sys
import tempfile

from lxml import etree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validieren import validieren  # noqa: E402

PAKET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUELLE = {"cii": "cii/cii-br-tmp-2-test.xml", "ubl": "ubl-inv/ubl-inv-br-tmp-2-test.xml"}
NS = {
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
    "qdt": "urn:un:unece:uncefact:data:standard:QualifiedDataType:100",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "ubl": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cn": "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2",
}
XR = "urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"
FELDER = json.load(open(os.path.join(PAKET, "daten", "felder.json"), encoding="utf-8"))

# kurze Pfade für Stellen ohne eigene Feldnummer
T = "/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction"
V, L, A = T + "/ram:ApplicableHeaderTradeAgreement", T + "/ram:ApplicableHeaderTradeDelivery", T + "/ram:ApplicableHeaderTradeSettlement"
P = T + "/ram:IncludedSupplyChainTradeLineItem"
SUMME = A + "/ram:SpecifiedTradeSettlementHeaderMonetarySummation"
U, UP = "/ubl:Invoice", "/ubl:Invoice/cac:InvoiceLine"


class Rechnung:
    """Rechnung mit Zugriff über Feldnummern (BT-…, BG-…) oder XPath."""

    def __init__(self, syntax, wurzel):
        self.syntax, self.wurzel = syntax, wurzel

    def finde(self, ort):
        pfad = FELDER[ort][self.syntax] if ort in FELDER else ort
        treffer = self.wurzel.getroottree().xpath(pfad, namespaces=NS)
        if not treffer:
            raise LookupError(f"{self.syntax}: {ort} nicht gefunden ({pfad})")
        return treffer

    def weg(self, *orte):
        """Entfernt Felder; Elemente, die dadurch leer werden, ebenfalls."""
        for ort in orte:
            for e in self.finde(ort):
                if not isinstance(e, etree._Element):  # Attribut
                    del e.getparent().attrib[e.attrname]
                    continue
                while True:
                    eltern = e.getparent()
                    eltern.remove(e)
                    if len(eltern) or (eltern.text or "").strip() or eltern is self.wurzel:
                        break
                    e = eltern

    def setze(self, ort, wert):
        for e in self.finde(ort):
            if isinstance(e, etree._Element):
                e.text = wert
            else:
                e.getparent().set(e.attrname, wert)

    def attr(self, ort, name, wert):
        for e in self.finde(ort):
            if wert is None:
                e.attrib.pop(name, None)
            else:
                e.set(name, wert)

    def dazu(self, ort, xml, wo="in"):
        """Fügt ein Element ein: 'in' (am Ende von ort), 'vor' oder 'nach' ort."""
        praefixe = " ".join(f'xmlns:{p}="{u}"' for p, u in NS.items())
        neu = list(etree.fromstring(f"<x {praefixe}>{xml}</x>"))
        ziel = self.finde(ort)[0]
        if wo == "in":
            ziel.extend(neu)
        elif wo == "vor":
            for n in neu:
                ziel.addprevious(n)
        else:
            for n in reversed(neu):
                ziel.addnext(n)

    def kopie(self, ort):
        """Verdoppelt das erste Element."""
        e = self.finde(ort)[0]
        e.addnext(copy.deepcopy(e))

    def xml(self, hinweis):
        w = copy.deepcopy(self.wurzel)
        etree.cleanup_namespaces(w, keep_ns_prefixes=[p for p in ("rsm", "ram", "udt", "qdt", "cac", "cbc") if p in w.nsmap])
        etree.indent(w, " ")
        return (f'<?xml version="1.0" encoding="UTF-8"?>\n<!-- {hinweis} -->\n' + etree.tostring(w, encoding="unicode") + "\n").encode()


def kuerzen(r):
    """Aus der KoSIT-Testrechnung wird eine fehlerfreie Rechnung mit einer Position."""
    cii = r.syntax == "cii"
    if cii:
        r.weg(P + "[2]", V + "/ram:SellerTradeParty/ram:DefinedTradeContact/ram:DepartmentName", V + "/ram:BuyerTradeParty/ram:DefinedTradeContact/ram:DepartmentName",
              A + "/ram:ApplicableTradeTax[2]/ram:TaxPointDate")
        r.setze(P + "//ram:BasisQuantity", "1")
        r.setze(P + "//ram:GrossPriceProductTradePrice/ram:ChargeAmount", "168.125")
        r.setze("BT-146", "158.125")
        r.setze("BT-147", "10")
        r.dazu(P + "//ram:NetPriceProductTradePrice", '<ram:BasisQuantity unitCode="XPP">1</ram:BasisQuantity>')
        r.setze("BT-129", "30")
        r.weg(V + "/ram:AdditionalReferencedDocument[2]/ram:URIID")
        r.dazu(V + "/ram:AdditionalReferencedDocument[2]", '<ram:AttachmentBinaryObject mimeCode="application/pdf" filename="Anhang_02.pdf">VGVzdA==</ram:AttachmentBinaryObject>')
        r.finde(L + "/ram:ShipToTradeParty/ram:ID")[0].tag = "{%s}GlobalID" % NS["ram"]
        for zeile, betrag, basis in ((P + "//ram:SpecifiedTradeAllowanceCharge", "20", "200"), (A + "/ram:SpecifiedTradeAllowanceCharge", "10", "100")):
            r.setze(zeile + "/ram:CalculationPercent", "10")
            r.setze(zeile + "/ram:BasisAmount", basis)
            r.setze(zeile + "/ram:ActualAmount", betrag)
        # ein Zeitraum für Rechnung und Position
        for zeile in (P + "//ram:BillingSpecifiedPeriod", A + "/ram:BillingSpecifiedPeriod"):
            r.setze(zeile + "/ram:StartDateTime/udt:DateTimeString", "20180401")
            r.setze(zeile + "/ram:EndDateTime/udt:DateTimeString", "20180430")
    else:
        r.weg(UP + "[2]", U + "/cbc:Note[2]", U + "/cac:BillingReference[2]", U + "/cac:AllowanceCharge[4]", U + "/cac:AllowanceCharge[2]",
              UP + "/cac:AllowanceCharge[4]", UP + "/cac:AllowanceCharge[2]", UP + "//cac:CommodityClassification[2]", UP + "//cac:AdditionalItemProperty[2]",
              U + "/cac:AdditionalDocumentReference[2]/cac:Attachment/cac:ExternalReference")
        r.dazu(U + "/cac:AdditionalDocumentReference[2]", '<cac:Attachment><cbc:EmbeddedDocumentBinaryObject mimeCode="application/pdf" filename="Anhang_02.pdf">VGVzdA==</cbc:EmbeddedDocumentBinaryObject></cac:Attachment>')
        for zeile in (UP + "/cac:InvoicePeriod", U + "/cac:InvoicePeriod"):
            r.setze(zeile + "/cbc:StartDate", "2018-04-01")
            r.setze(zeile + "/cbc:EndDate", "2018-04-30")
    r.attr("BT-71", "schemeID", "0088")
    for bt, wert in {"BT-106": "4743.75", "BT-107": "10", "BT-108": "10", "BT-109": "4743.75", "BT-110": "901.31", "BT-111": "901.31",
                     "BT-112": "5645.06", "BT-115": "5645.06"}.items():
        r.setze(bt, wert)
    s = A + "/ram:ApplicableTradeTax[ram:CategoryCode='S']" if cii else U + "/cac:TaxTotal/cac:TaxSubtotal[cac:TaxCategory/cbc:ID='S']"
    r.setze(s + ("/ram:BasisAmount" if cii else "/cbc:TaxableAmount"), "4743.75")
    r.setze(s + ("/ram:CalculatedAmount" if cii else "/cbc:TaxAmount"), "901.31")


# --- Grundfassungen: fehlerfreie Rechnungen, von denen die Testfälle ausgehen -----------------

def kategorie(code, satz, grund=None):
    """Alle Positionen, Nachlässe, Zuschläge und die Aufschlüsselung in einer Steuerkategorie."""
    def bauen(r):
        cii = r.syntax == "cii"
        zweite = A + "/ram:ApplicableTradeTax[ram:CategoryCode='E']" if cii else U + "/cac:TaxTotal/cac:TaxSubtotal[cac:TaxCategory/cbc:ID='E']"
        if grund:
            muster = '<ram:ExemptionReason>{}</ram:ExemptionReason>' if cii else '<cbc:TaxExemptionReason>{}</cbc:TaxExemptionReason>'
            r.dazu("BT-116" if cii else "BT-119", muster.format(grund), "vor" if cii else "nach")
        r.weg(zweite)
        for bt in ("BT-151", "BT-95", "BT-102", "BT-118"):
            r.setze(bt, code)
        steuer = f"{4743.75 * float(satz or 0) / 100:.2f}"
        for bt in ("BT-152", "BT-96", "BT-103", "BT-119"):
            if satz is None and bt != "BT-119":  # in der Aufschlüsselung verlangt BR-DE-14 immer einen Satz
                r.weg(bt)
            else:
                r.setze(bt, satz or "0")
        for bt, wert in {"BT-117": steuer, "BT-110": steuer, "BT-111": steuer, "BT-112": f"{4743.75 + float(steuer):.2f}", "BT-115": f"{4743.75 + float(steuer):.2f}"}.items():
            r.setze(bt, wert)
        if code == "O":  # nicht steuerbar: keine USt-IdNrn. erlaubt
            r.weg("BG-11", *([V + "/ram:SellerTradeParty/ram:SpecifiedTaxRegistration[ram:ID/@schemeID='VA']", V + "/ram:BuyerTradeParty/ram:SpecifiedTaxRegistration"] if cii else
                             [U + "/cac:AccountingSupplierParty//cac:PartyTaxScheme[cac:TaxScheme/cbc:ID='VAT']", U + "/cac:AccountingCustomerParty//cac:PartyTaxScheme"]))
        if code == "B":  # Split Payment: nur inländische Rechnungen in Italien
            for bt in ("BT-40", "BT-55", "BT-69", "BT-80", "BT-159"):
                r.setze(bt, "IT")
    return bauen


def lastschrift(r):
    r.setze("BT-81", "59")
    r.weg("BG-17")
    if r.syntax == "cii":
        r.weg(A + "/ram:SpecifiedTradeSettlementPaymentMeans/ram:PayeeSpecifiedCreditorFinancialInstitution")
        r.dazu(A + "/ram:SpecifiedTradeSettlementPaymentMeans", "<ram:PayerPartyDebtorFinancialAccount><ram:IBANID>DE75512108001245126199</ram:IBANID></ram:PayerPartyDebtorFinancialAccount>")
        r.dazu(A + "/ram:PaymentReference", "<ram:CreditorReferenceID>DE98ZZZ09999999999</ram:CreditorReferenceID>", "vor")
        r.dazu(A + "/ram:SpecifiedTradePaymentTerms", "<ram:DirectDebitMandateID>MANDAT-1</ram:DirectDebitMandateID>")
    else:
        r.dazu(U + "/cac:PaymentMeans", "<cac:PaymentMandate><cbc:ID>MANDAT-1</cbc:ID><cac:PayerFinancialAccount><cbc:ID>DE75512108001245126199</cbc:ID></cac:PayerFinancialAccount></cac:PaymentMandate>")
        r.dazu(U + "/cac:AccountingSupplierParty/cac:Party/cac:PartyIdentification", '<cac:PartyIdentification><cbc:ID schemeID="SEPA">DE98ZZZ09999999999</cbc:ID></cac:PartyIdentification>', "nach")


def karte(r):
    r.setze("BT-81", "48")
    r.weg("BG-17")
    if r.syntax == "cii":
        r.weg(A + "/ram:SpecifiedTradeSettlementPaymentMeans/ram:PayeeSpecifiedCreditorFinancialInstitution")
        r.dazu(A + "/ram:SpecifiedTradeSettlementPaymentMeans", "<ram:ApplicableTradeSettlementFinancialCard><ram:ID>1234</ram:ID></ram:ApplicableTradeSettlementFinancialCard>")
    else:
        r.dazu(U + "/cac:PaymentMeans", "<cac:CardAccount><cbc:PrimaryAccountNumberID>1234</cbc:PrimaryAccountNumberID><cbc:NetworkID>VISA</cbc:NetworkID></cac:CardAccount>")


def extension(r):
    r.setze("BT-24", XR + "#conformant#urn:xeinkauf.de:kosit:extension:xrechnung_3.0")
    if r.syntax == "ubl":
        unter = ('<cac:SubInvoiceLine><cbc:ID>1.{n}</cbc:ID><cbc:InvoicedQuantity unitCode="XPP">1</cbc:InvoicedQuantity><cbc:LineExtensionAmount currencyID="EUR">{b}</cbc:LineExtensionAmount>'
                 '<cac:Item><cbc:Name>Teil {n}</cbc:Name><cac:ClassifiedTaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>19</cbc:Percent><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:ClassifiedTaxCategory></cac:Item>'
                 '<cac:Price><cbc:PriceAmount currencyID="EUR">{b}</cbc:PriceAmount></cac:Price></cac:SubInvoiceLine>')
        r.dazu(UP, unter.format(n=1, b="4000") + unter.format(n=2, b="743.75"))
        r.dazu(U + "/cac:AllowanceCharge[1]", '<cac:PrepaidPayment><cbc:ID>Umlage</cbc:ID><cbc:PaidAmount currencyID="EUR">50</cbc:PaidAmount><cbc:InstructionID>Beispiel</cbc:InstructionID></cac:PrepaidPayment>', "vor")
        r.setze("BT-115", "5695.06")


def cvd(r):
    r.setze("BT-24", XR + "#compliant#urn:xeinkauf.de:kosit:xrechnung:cvd_0.9")
    r.setze("BT-158", "M1")
    r.attr("BT-158", "listID", "CVD")
    r.attr("BT-158", "listVersionID", None)
    r.setze("BT-160", "cva")
    r.setze("BT-161", "clean")


GRUND = {
    "standard": lambda r: None,
    "S": kategorie("S", "19"),
    "Z": kategorie("Z", "0"),
    "E": kategorie("E", "0", "Steuerfrei"),
    "AE": kategorie("AE", "0", "Reverse charge"),
    "K": kategorie("K", "0", "Intra-community supply"),
    "G": kategorie("G", "0", "Export outside the EU"),
    "O": kategorie("O", None, "Not subject to VAT"),
    "L": kategorie("L", "7"),
    "M": kategorie("M", "4"),
    "B": kategorie("B", "22"),
    "lastschrift": lastschrift,
    "karte": karte,
    "extension": extension,
    "cvd": cvd,
}

# Meldungen, die auch die fehlerfreie Grundfassung auslöst: Die CEN-Regeln kennen die
# Erweiterungen CVD und Extension nicht. KoSIT stuft diese Meldungen deshalb dort herab.
BEKANNT = {("cii", "cvd"): {"BR-CL-13"}, ("ubl", "cvd"): {"BR-CL-13"}, ("ubl", "extension"): {"BR-CO-16", "UBL-CR-470", "UBL-CR-646"}}

# --- Testfälle ---------------------------------------------------------------------------------

FAELLE = {}  # (Code, Syntax) -> (Grundfassung, Regelfassung, Änderungen)
NIE = {}  # (Code, Syntax) -> Grund, warum die Regel trotz des Fehlers nie anschlägt


def weg(*orte):
    return lambda r: r.weg(*orte)


def setze(ort, wert):
    return lambda r: r.setze(ort, wert)


def attr(ort, name, wert):
    return lambda r: r.attr(ort, name, wert)


def dazu(ort, xml, wo="in"):
    return lambda r: r.dazu(ort, xml, wo)


def kopie(ort):
    return lambda r: r.kopie(ort)


def fall(code, *aenderungen, basis="standard", fassung=None, nur=None):
    """Testfall für beide Syntaxen, oder nur='cii' bzw. nur='ubl'."""
    for syntax in (nur,) if nur else ("cii", "ubl"):
        FAELLE[code, syntax] = (basis, fassung, aenderungen)


def nie(code, grund, *aenderungen, nur=None, **weitere):
    """Wie fall(), aber die Regel schlägt trotz des Fehlers nicht an."""
    fall(code, *aenderungen, nur=nur, **weitere)
    for syntax in (nur,) if nur else ("cii", "ubl"):
        NIE[code, syntax] = grund


def lade_faelle():
    pfad = os.path.join(PAKET, "werkzeuge", "testfaelle.py")
    with open(pfad, encoding="utf-8") as f:
        exec(compile(f.read(), pfad, "exec"), globals())


def bauer(arbeit):
    """Liefert eine Funktion, die aus Grundfassung und Änderungen eine Rechnung baut."""
    vorlagen = {}
    for syntax, datei in QUELLE.items():
        pfad = os.path.join(arbeit, "quellen", "xrechnung-schematron", "test", "instances", datei)
        wurzel = etree.parse(pfad, etree.XMLParser(remove_comments=True, remove_pis=True, remove_blank_text=True, resolve_entities=False, no_network=True)).getroot()
        r = Rechnung(syntax, wurzel)
        kuerzen(r)
        vorlagen[syntax] = r

    def baue(syntax, basis, aenderungen=()):
        r = Rechnung(syntax, copy.deepcopy(vorlagen[syntax].wurzel))
        GRUND[basis](r)
        for a in aenderungen:
            a(r)
        return r
    return baue


def main():
    arbeit, nur = sys.argv[1], set(sys.argv[2:])
    maengel = []

    def melde(text):
        maengel.append(text)
        print(text)

    lade_faelle()
    regeln = json.load(open(os.path.join(PAKET, "daten", "regeln.json"), encoding="utf-8"))["regeln"]
    baue = bauer(arbeit)
    ausgang = "Ausgangspunkt: KoSIT xrechnung-schematron, test/instances/{} (Apache-2.0), geändert."

    je_fassung = {}  # Regelfassung -> {name: xml}
    for syntax in QUELLE:
        for basis in GRUND:
            xml = baue(syntax, basis).xml(f"Fehlerfreie Rechnung ({basis}). {ausgang.format(QUELLE[syntax])}")
            je_fassung.setdefault(None, {})[f"{syntax}--{basis}"] = xml
    geplant = {}
    for (code, syntax), (basis, fassung, aenderungen) in FAELLE.items():
        if nur and code not in nur:
            continue
        if syntax.upper() not in regeln[code]["stufe"]:
            melde(f"ENTFALLEN {code}: Regel gibt es in {syntax} nicht mehr, Testfall anpassen")
            continue
        try:
            r = baue(syntax, basis, aenderungen)
        except (LookupError, IndexError) as e:
            melde(f"NICHT GEBAUT {code} {e}")
            continue
        xml = r.xml(f"Testrechnung für {code}. {ausgang.format(QUELLE[syntax])}")
        name = f"{syntax}--{basis}--{code}"
        geplant[code, syntax] = (name, basis, fassung)
        je_fassung.setdefault(fassung, {})[name] = xml
        if fassung:
            je_fassung[fassung][f"{syntax}--{basis}"] = je_fassung[None][f"{syntax}--{basis}"]

    with tempfile.TemporaryDirectory() as tmp:
        ergebnis = {}
        for fassung, rechnungen in je_fassung.items():
            for name, e in validieren(arbeit, rechnungen, os.path.join(tmp, str(fassung)), (fassung,) if fassung else ("cen", "xr")).items():
                ergebnis[fassung, name] = None if None in e.values() else {c for codes in e.values() for c in codes}
    for syntax in QUELLE:
        for basis in GRUND:
            gemeldet = ergebnis[None, f"{syntax}--{basis}"]
            if gemeldet != BEKANNT.get((syntax, basis), set()):
                melde(f"GRUNDFASSUNG NICHT FEHLERFREI {syntax} {basis}: {sorted(gemeldet) if gemeldet is not None else 'Abbruch'}")

    nachweise = {}
    ziel = os.path.join(PAKET, "testrechnungen")
    for (code, syntax), (name, basis, fassung) in geplant.items():
        vorher, nachher = ergebnis[fassung, f"{syntax}--{basis}"], ergebnis[fassung, name]
        if (code, syntax) in NIE:
            if nachher is None or code in nachher:
                melde(f"SCHLÄGT DOCH AN {code} {syntax} ({basis})")
            else:
                nachweise.setdefault(code, {})[syntax.upper()] = {"fassung": fassung or "aktuell", "nie": NIE[code, syntax]}
            continue
        if nachher is None or code not in nachher or vorher is None or code in vorher:
            melde(f"NICHT BELEGT {code} {syntax} ({basis}): {'Abbruch' if nachher is None else sorted(nachher)[:8]}{' (auch ohne Änderung)' if vorher and code in vorher else ''}")
            continue
        nachweise.setdefault(code, {})[syntax.upper()] = {"fassung": fassung or "aktuell", "gemeldet": sorted(nachher)}
        if not nur:
            os.makedirs(os.path.join(ziel, syntax), exist_ok=True)
            with open(os.path.join(ziel, syntax, code + ".xml"), "wb") as f:
                f.write(je_fassung[fassung][name])
    if not nur:
        for syntax in QUELLE:
            for basis in GRUND:
                with open(os.path.join(ziel, syntax, f"fehlerfrei-{basis}.xml"), "wb") as f:
                    f.write(je_fassung[None][f"{syntax}--{basis}"])
        schluessel = [c for c in regeln if c in nachweise]
        with open(os.path.join(PAKET, "daten", "nachweise.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write("{\n" + ",\n".join(f" {json.dumps(c)}: {json.dumps(nachweise[c])}" for c in schluessel) + "\n}\n")
    treffer = [("nie" if "nie" in e else "belegt") for n in nachweise.values() for e in n.values()]
    offen = [c for c in regeln if not c.startswith(("CII-", "UBL-")) and (not nur or c in nur) and set(nachweise.get(c, {})) != set(regeln[c]["stufe"])]
    print(f"{len(geplant)} Testrechnungen: {treffer.count('belegt')} belegen ihre Regel, bei {treffer.count('nie')} schlägt die Regel nie an. Codes ohne vollständigen Nachweis: {offen or 'keine'}")
    sys.exit(1 if maengel or offen else 0)


if __name__ == "__main__":
    main()
