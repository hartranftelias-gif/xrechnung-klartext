"""Testfälle für testrechnungen.py: je Regel die Änderung, die den Fehler erzeugt.

fall(Code, Änderungen…, basis=Grundfassung, fassung=ältere CEN-Fassung, nur=Syntax)
nie(Code, Grund, Änderungen…, …) steht für Regeln, die trotz des Fehlers nie anschlagen.
"""
# Stellen ohne eigene Feldnummer
VK = {"cii": V + "/ram:SellerTradeParty", "ubl": U + "/cac:AccountingSupplierParty/cac:Party"}
NACHLASS = A + "/ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator='false']"
UNTER = UP + "/cac:SubInvoiceLine"


def steuerkennungen_weg(nur_ust=False):
    """Verkäufer ohne Steuervertreter und ohne USt-IdNr. (und ohne Steuernummer)."""
    def aendern(r):
        r.weg("BG-11")
        if r.syntax == "cii":
            r.weg(VK["cii"] + "/ram:SpecifiedTaxRegistration" + ("[ram:ID/@schemeID='VA']" if nur_ust else ""))
        else:
            r.weg(VK["ubl"] + "/cac:PartyTaxScheme" + ("[cac:TaxScheme/cbc:ID='VAT']" if nur_ust else ""))
    return aendern


def ustidnr_dazu(r):
    if r.syntax == "cii":
        r.dazu(VK["cii"], '<ram:SpecifiedTaxRegistration><ram:ID schemeID="VA">DE123456789</ram:ID></ram:SpecifiedTaxRegistration>')
    else:
        r.dazu(VK["ubl"] + "/cac:PartyLegalEntity", "<cac:PartyTaxScheme><cbc:CompanyID>DE123456789</cbc:CompanyID><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>", "vor")


def leeren(ort):
    """Gruppe behalten, aber alle Angaben darin entfernen."""
    def aendern(r):
        for e in r.finde(ort):
            for kind in list(e):
                e.remove(kind)
    return aendern


def datum(ort, wert):
    """Datum im Format der Syntax setzen."""
    return lambda r: r.setze(ort, wert.replace("-", "") if r.syntax == "cii" else wert)


def satz_dazu(kategorie):
    return lambda r: r.dazu(kategorie, "<ram:RateApplicablePercent>0</ram:RateApplicablePercent>" if r.syntax == "cii" else "<cbc:Percent>0</cbc:Percent>", "nach")


def grund_dazu(r):
    if r.syntax == "cii":
        r.dazu("BT-116", "<ram:ExemptionReason>Test</ram:ExemptionReason>", "vor")
    else:
        r.dazu("BT-119", "<cbc:TaxExemptionReason>Test</cbc:TaxExemptionReason>", "nach")


def kategorie_s(kategorie, satz):
    """Eine Stelle auf Normalsatz umstellen."""
    def aendern(r):
        r.setze(kategorie, "S")
        satz_dazu(kategorie)(r)
        r.setze(satz, "19")
    return aendern


IMMER_WAHR = 'Der amtliche Prüfausdruck ist immer erfüllt ("true()").'

# Pflichtangaben
fall("BR-01", weg("BT-24"))
fall("BR-02", weg("BT-1"))
fall("BR-03", weg("BT-2"))
fall("BR-04", weg("BT-3"))
fall("BR-05", weg("BT-5"))
fall("BR-06", weg("BT-27"))
fall("BR-07", weg("BT-44"))
fall("BR-08", weg("BG-5"))
fall("BR-09", weg("BT-40"))
fall("BR-10", weg("BG-8"))
fall("BR-11", weg("BT-55"))
fall("BR-12", weg("BT-106"))
fall("BR-13", weg("BT-109"))
fall("BR-14", weg("BT-112"))
fall("BR-15", weg("BT-115"))
fall("BR-16", weg("BG-25"))
fall("BR-17", weg("BT-59"))
fall("BR-18", weg("BT-62"))
fall("BR-19", weg("BG-12"))
fall("BR-20", weg("BT-69"))
fall("BR-21", weg("BT-126"))
fall("BR-22", weg("BT-129"))
fall("BR-23", weg("BT-130"))
fall("BR-24", weg("BT-131"))
fall("BR-25", weg("BT-153"))
fall("BR-26", weg("BT-146"))
fall("BR-27", setze("BT-146", "-158.125"))
fall("BR-28", setze("BT-148", "-168.125"))
fall("BR-29", datum("BT-74", "2018-03-31"))
fall("BR-30", datum("BT-135", "2018-03-31"))
fall("BR-31", weg("BT-92"))
fall("BR-32", weg("BT-95"))
fall("BR-33", weg("BT-97", "BT-98"))
fall("BR-36", weg("BT-99"))
fall("BR-37", weg("BT-102"))
fall("BR-38", weg("BT-104", "BT-105"))
fall("BR-41", weg("BT-136"))
fall("BR-42", weg("BT-139", "BT-140"))
fall("BR-43", weg("BT-141"))
fall("BR-44", weg("BT-144", "BT-145"))
fall("BR-45", weg("BT-116"), basis="S")
fall("BR-46", weg("BT-117"), basis="S")
fall("BR-47", weg("BT-118"), basis="S")
fall("BR-48", weg("BT-119"), basis="S")
fall("BR-49", weg("BT-81"))
fall("BR-50", setze("BT-84", ""))
fall("BR-51", setze("BT-87", "1234567890123456"), basis="karte")
fall("BR-52", weg("BT-122"))
fall("BR-53", weg("BT-111"))
fall("BR-54", weg("BT-161"))
fall("BR-55", weg("BT-25"))
fall("BR-56", weg("BT-63"))
fall("BR-57", weg("BT-80"))
fall("BR-61", weg("BT-84"), nur="cii")
fall("BR-61", weg("BG-17"), nur="ubl")
fall("BR-62", attr("BT-34", "schemeID", None))
fall("BR-63", attr("BT-49", "schemeID", None))
fall("BR-64", attr("BT-157", "schemeID", None))
fall("BR-65", attr("BT-158", "listID", None))
fall("BR-66", weg(NACHLASS + "/ram:ChargeIndicator"), fassung="1.3.14.2", nur="cii")
fall("BR-66", kopie("BG-16"), basis="karte", fassung="1.3.14.2", nur="ubl")
fall("BR-67", kopie("BG-16"), basis="lastschrift", fassung="1.3.14.2", nur="ubl")

# Steuerkategorien: Abweichungen je Kategorie, dann die gemeinsamen Muster
IGIC_IPSI = {"IG": {"cii": "M", "ubl": "L"}, "IP": {"cii": "L", "ubl": "M"}, "AF": {"cii": "L", "ubl": "L"}, "AG": {"cii": "M", "ubl": "M"}}
for kuerzel, grund_je_syntax in {**{k: {"cii": b, "ubl": b} for k, b in {"S": "S", "Z": "Z", "E": "E", "AE": "AE", "IC": "K", "G": "G", "O": "O"}.items()}, **IGIC_IPSI}.items():
    for syn, b in grund_je_syntax.items():
        o = {"basis": b, "nur": syn, "fassung": "1.3.16" if kuerzel in ("AF", "AG") else None}
        regel = f"BR-{kuerzel}-"
        # im CII-Format prüft BR-O-01 nur auf doppelte Zeilen
        fall(regel + "01", kopie("BG-23") if kuerzel == "O" else weg("BG-23"), **o)
        ohne = {"IC": weg("BT-48"), "G": steuerkennungen_weg(nur_ust=True), "O": ustidnr_dazu}.get(kuerzel, steuerkennungen_weg())
        for nr in ("02", "03", "04"):
            fall(regel + nr, ohne, **o)
        for nr, kat, satz in (("05", "BT-151", "BT-152"), ("06", "BT-95", "BT-96"), ("07", "BT-102", "BT-103")):
            falsch = satz_dazu(kat) if kuerzel == "O" else setze(satz, {"S": "0"}.get(kuerzel, "-1" if kuerzel in IGIC_IPSI else "19"))
            fall(regel + nr, falsch, **o)
        if kuerzel in IGIC_IPSI and syn == "cii":
            nie(regel + "08", "Der Prüfausdruck sucht den Steuersatz eine Ebene zu hoch und findet nie einen.", setze("BT-116", "4700"), **o)
            nie(regel + "09", IMMER_WAHR, setze("BT-117", "5"), **o)
        else:
            fall(regel + "08", setze("BT-116", "4700"), **o)
            fall(regel + "09", setze("BT-117", "5"), **o)
        fall(regel + "10", grund_dazu if kuerzel in ("S", "Z", *IGIC_IPSI) else weg("BT-120"), **o)
fall("BR-IC-11", weg("BT-72", "BG-14"), basis="K")
fall("BR-IC-12", weg("BT-80"), basis="K")
fall("BR-O-11", kopie("BG-23"), setze(f"({A}/ram:ApplicableTradeTax)[1]/ram:CategoryCode", "S"), basis="O", nur="cii")
fall("BR-O-11", kopie("BG-23"), setze(f"({U}/cac:TaxTotal/cac:TaxSubtotal)[1]/cac:TaxCategory/cbc:ID", "S"), basis="O", nur="ubl")
fall("BR-O-12", kategorie_s("BT-151", "BT-152"), basis="O")
fall("BR-O-13", kategorie_s("BT-95", "BT-96"), basis="O")
fall("BR-O-14", kategorie_s("BT-102", "BT-103"), basis="O")
fall("BR-B-01", setze("BT-55", "DE"), basis="B")
fall("BR-B-02", setze("BT-95", "S"), basis="B")

# Zusammenhänge und Rechenregeln
fall("BR-CO-03", dazu(f"({A}/ram:ApplicableTradeTax/ram:TaxPointDate)[1]", "<ram:DueDateTypeCode>29</ram:DueDateTypeCode>", "nach"), nur="cii")
fall("BR-CO-03", dazu("BG-14", "<cbc:DescriptionCode>35</cbc:DescriptionCode>"), nur="ubl")
fall("BR-CO-04", weg("BT-151"))
nie("BR-CO-05", IMMER_WAHR, setze("BT-98", "95"), setze("BT-97", "Freight"))
nie("BR-CO-06", IMMER_WAHR, setze("BT-105", "FC"), setze("BT-104", "Packing"))
nie("BR-CO-07", IMMER_WAHR, setze("BT-140", "95"), setze("BT-139", "Freight"))
nie("BR-CO-08", IMMER_WAHR, setze("BT-145", "FC"), setze("BT-144", "Packing"))
fall("BR-CO-09", setze("BT-31", "123456789"))
fall("BR-CO-10", setze("BT-106", "4700"))
fall("BR-CO-11", setze("BT-107", "20"))
fall("BR-CO-12", setze("BT-108", "20"))
fall("BR-CO-13", setze("BT-109", "4700"))
fall("BR-CO-14", setze("BT-110", "900"))
fall("BR-CO-15", setze("BT-112", "5600"))
fall("BR-CO-16", setze("BT-115", "5600"))
fall("BR-CO-17", setze("BT-117", "800"), basis="S")
fall("BR-CO-18", weg("BG-23"))
fall("BR-CO-19", leeren("BG-14"))
fall("BR-CO-20", leeren("BG-26"))
fall("BR-CO-21", weg("BT-97", "BT-98"))
fall("BR-CO-22", weg("BT-104", "BT-105"))
fall("BR-CO-23", weg("BT-139", "BT-140"))
fall("BR-CO-24", weg("BT-144", "BT-145"))
fall("BR-CO-25", weg("BT-9", "BT-20"), fassung="1.3.15")
fall("BR-CO-26", weg("BT-29", "BT-30"), steuerkennungen_weg(nur_ust=True))
nie("BR-CO-27", "Eine allgemeinere Regel davor greift für dieselbe Stelle, deshalb wird diese nie ausgewertet.", setze("BT-81", "59"), weg("BG-17"), fassung="1.3.15", nur="cii")

# Nachkommastellen
for nr, bt in {"01": "BT-92", "02": "BT-93", "05": "BT-99", "06": "BT-100", "09": "BT-106", "10": "BT-107", "11": "BT-108", "12": "BT-109",
               "14": "BT-112", "16": "BT-113", "18": "BT-115", "19": "BT-116", "20": "BT-117", "23": "BT-131", "24": "BT-136", "25": "BT-137",
               "27": "BT-141", "28": "BT-142"}.items():
    fall("BR-DEC-" + nr, setze(bt, "10.001"))
WAEHRUNG_IM_BETRAG = "Der Prüfausdruck sucht die Währung innerhalb des Betrags und findet sie dort nie. Stattdessen meldet UBL-DT-01 den Fehler."
fall("BR-DEC-13", weg("BT-111", "BT-6"), setze("BT-110", "10.001"), nur="cii")  # schweigt, sobald ein zweiter Steuerbetrag da ist
nie("BR-DEC-13", WAEHRUNG_IM_BETRAG, setze("BT-110", "10.001"), nur="ubl")
fall("BR-DEC-15", setze("BT-111", "10.001"), nur="cii")
nie("BR-DEC-15", WAEHRUNG_IM_BETRAG, setze("BT-111", "10.001"), nur="ubl")
fall("BR-DEC-17", setze("BT-114", "0.001"), nur="cii")
fall("BR-DEC-17", dazu("BT-113", '<cbc:PayableRoundingAmount currencyID="EUR">0.001</cbc:PayableRoundingAmount>', "nach"), nur="ubl")

# Codelisten
fall("BR-CL-01", setze("BT-3", "999"))
fall("BR-CL-03", attr("BT-111", "currencyID", "EURO"))
fall("BR-CL-04", setze("BT-5", "EURO"))
fall("BR-CL-05", setze("BT-6", "PFUND"))
fall("BR-CL-06", dazu(f"({A}/ram:ApplicableTradeTax/ram:TaxPointDate)[1]", "<ram:DueDateTypeCode>99</ram:DueDateTypeCode>", "nach"), nur="cii")
fall("BR-CL-06", dazu("BG-14", "<cbc:DescriptionCode>99</cbc:DescriptionCode>"), nur="ubl")
fall("BR-CL-07", setze(P + "//ram:ReferenceTypeCode", "XX1"), nur="cii")
fall("BR-CL-07", attr("BT-128", "schemeID", "XX1"), nur="ubl")
fall("BR-CL-08", setze("BT-21", "XXX"), nur="cii")
fall("BR-CL-08", setze("BT-21", "#XXX#Bemerkung"), nur="ubl")
fall("BR-CL-10", attr("BT-29", "schemeID", "ABC"))
fall("BR-CL-11", attr("BT-30", "schemeID", "ABC"))
fall("BR-CL-13", attr("BT-158", "listID", "XXX"))
fall("BR-CL-14", setze("BT-55", "Deutschland"))
fall("BR-CL-15", setze("BT-159", "Deutschland"))
fall("BR-CL-16", setze("BT-81", "999"))
fall("BR-CL-17", setze("BT-95", "X"))
fall("BR-CL-18", setze("BT-151", "X"))
fall("BR-CL-19", setze("BT-98", "999"))
fall("BR-CL-20", setze("BT-105", "999"))
fall("BR-CL-21", attr("BT-157", "schemeID", "EAN"))
fall("BR-CL-22", setze("BT-121", "§ 19 UStG"))
fall("BR-CL-23", setze("BT-130", "Stk"))
fall("BR-CL-24", attr("BT-125", "mimeCode", "text/plain"))
fall("BR-CL-25", attr("BT-34", "schemeID", "MAIL"))
fall("BR-CL-26", attr("BT-71", "schemeID", "ABC"))

# XRechnung
fall("BR-DE-1", weg("BG-16"))
fall("BR-DE-2", weg("BG-6"))
fall("BR-DE-3", weg("BT-37"))
fall("BR-DE-4", weg("BT-38"))
fall("BR-DE-5", weg("BT-41"))
fall("BR-DE-6", weg("BT-42"))
fall("BR-DE-7", weg("BT-43"))
fall("BR-DE-8", weg("BT-52"))
fall("BR-DE-9", weg("BT-53"))
fall("BR-DE-10", weg("BT-77"))
fall("BR-DE-11", weg("BT-78"))
fall("BR-DE-14", weg("BT-119"), basis="S")
fall("BR-DE-15", weg("BT-10"))
fall("BR-DE-16", steuerkennungen_weg())
fall("BR-DE-17", setze("BT-3", "386"))
fall("BR-DE-18", setze("BT-20", "#SKONTO#TAGE=14#PROZENT=2#"))
fall("BR-DE-19", setze("BT-84", "DE12345"))
fall("BR-DE-20", setze("BT-91", "DE12345"), basis="lastschrift")
fall("BR-DE-21", setze("BT-24", "urn:cen.eu:en16931:2017"))
fall("BR-DE-22", kopie(f"({V}/ram:AdditionalReferencedDocument[ram:AttachmentBinaryObject])[1]"), nur="cii")
fall("BR-DE-22", kopie(f"({U}/cac:AdditionalDocumentReference[cac:Attachment/cbc:EmbeddedDocumentBinaryObject])[1]"), nur="ubl")
fall("BR-DE-23-a", weg("BG-17"))
fall("BR-DE-23-b", dazu("BG-17", "<ram:ApplicableTradeSettlementFinancialCard><ram:ID>1234</ram:ID></ram:ApplicableTradeSettlementFinancialCard>", "vor"), nur="cii")
fall("BR-DE-23-b", dazu("BG-17", "<cac:CardAccount><cbc:PrimaryAccountNumberID>1234</cbc:PrimaryAccountNumberID><cbc:NetworkID>VISA</cbc:NetworkID></cac:CardAccount>", "vor"), nur="ubl")
fall("BR-DE-24-a", weg("BG-18"), basis="karte")
KONTO = {"cii": "<ram:PayeePartyCreditorFinancialAccount><ram:IBANID>DE75512108001245126199</ram:IBANID></ram:PayeePartyCreditorFinancialAccount>",
         "ubl": "<cac:PayeeFinancialAccount><cbc:ID>DE75512108001245126199</cbc:ID></cac:PayeeFinancialAccount>"}
for syn, konto in KONTO.items():
    fall("BR-DE-24-b", dazu("BG-16", konto), basis="karte", nur=syn)
fall("BR-DE-25-b", dazu("BG-16", KONTO["cii"]), basis="lastschrift", nur="cii")
fall("BR-DE-25-b", dazu("BG-19", KONTO["ubl"], "vor"), basis="lastschrift", nur="ubl")
fall("BR-DE-25-a", weg("BT-89", "BT-90", "BT-91"), basis="lastschrift", nur="cii")
fall("BR-DE-25-a", weg("BG-19", "BT-90"), basis="lastschrift", nur="ubl")
fall("BR-DE-26", setze("BT-3", "384"), weg("BG-3"))
fall("BR-DE-27", setze("BT-42", "k. A."))
fall("BR-DE-28", setze("BT-43", "buchhaltung"))
fall("BR-DE-30", weg("BT-90"), basis="lastschrift")
fall("BR-DE-31", weg("BT-91"), basis="lastschrift")
fall("BR-DE-CVD-01", weg("BT-12"), basis="cvd")
fall("BR-DE-CVD-02", weg("BT-17"), basis="cvd")
fall("BR-DE-CVD-03", attr("BT-158", "listID", "IB"), basis="cvd")
fall("BR-DE-CVD-04", setze("BT-158", "PKW"), basis="cvd")
fall("BR-DE-CVD-05", setze("BT-161", "sauber"), basis="cvd")
fall("BR-DE-CVD-06-a", setze("BT-160", "Farbe"), basis="cvd")
fall("BR-DE-CVD-06-b", attr("BT-158", "listID", "IB"), basis="cvd")
fall("BR-DE-TMP-32", weg("BT-72", "BG-14", "BG-26"))
fall("BR-TMP-CVD-01", attr("BT-158", "listID", "XXX"), basis="cvd")
fall("BR-TMP-2", setze("BT-124", "www.example.com/anlage.pdf"))
fall("BR-TMP-3", setze(P + "//ram:GrossPriceProductTradePrice/ram:BasisQuantity", "2"), nur="cii")
fall("BR-TMP-4", kopie("BT-123"), nur="cii")
fall("BR-TMP-5", kopie("BT-125"), nur="cii")
fall("BR-TMP-6", setze("BT-72", "2018-04-13Z"), nur="ubl")
fall("BR-TMP-7", setze("BT-72", "2018-04-13"), nur="cii")
fall("BR-DEX-01", attr("BT-125", "mimeCode", "text/plain"), basis="extension")
fall("BR-DEX-02", setze(f"({UNTER})[1]/cbc:LineExtensionAmount", "3000"), basis="extension", nur="ubl")
fall("BR-DEX-03", kopie(f"({UNTER})[1]/cac:Item/cac:ClassifiedTaxCategory"), basis="extension", nur="ubl")
fall("BR-DEX-04", attr("BT-29", "schemeID", "ABC"), basis="extension")
fall("BR-DEX-05", attr("BT-30", "schemeID", "ABC"), basis="extension")
fall("BR-DEX-06", attr("BT-157", "schemeID", "EAN"), basis="extension")
fall("BR-DEX-07", attr("BT-34", "schemeID", "MAIL"), basis="extension")
fall("BR-DEX-08", attr("BT-71", "schemeID", "ABC"), basis="extension")
fall("BR-DEX-09", setze("BT-115", "5600"), basis="extension", nur="ubl")
fall("BR-DEX-10", weg("BT-DEX-001"), basis="extension", nur="ubl")
fall("BR-DEX-11", weg("BT-DEX-002"), basis="extension", nur="ubl")
fall("BR-DEX-12", weg("BT-DEX-003"), basis="extension", nur="ubl")
fall("BR-DEX-13", setze("BT-DEX-002", "50.001"), basis="extension", nur="ubl")
fall("BR-DEX-14", attr("BT-DEX-002", "currencyID", "USD"), basis="extension", nur="ubl")
fall("BR-DEX-15", dazu("BT-126", "<ram:ParentLineID>1</ram:ParentLineID>", "nach"), basis="extension", nur="cii")

# Peppol
fall("PEPPOL-EN16931-R001", weg("BT-23"))
fall("PEPPOL-EN16931-R005", setze("BT-6", "EUR"))
fall("PEPPOL-EN16931-R008", setze("BT-12", ""))
fall("PEPPOL-EN16931-R010", weg("BT-49"))
fall("PEPPOL-EN16931-R020", weg("BT-34"))
fall("PEPPOL-EN16931-R040", setze("BT-92", "15"))
fall("PEPPOL-EN16931-R041", weg("BT-93"))
fall("PEPPOL-EN16931-R042", weg("BT-94"))
fall("PEPPOL-EN16931-R043", setze(U + "/cac:AllowanceCharge[1]/cbc:ChargeIndicator", "1"), nur="ubl")
fall("PEPPOL-EN16931-R043-1", setze(A + "/ram:SpecifiedTradeAllowanceCharge[1]/ram:ChargeIndicator/udt:Indicator", "1"), nur="cii")
fall("PEPPOL-EN16931-R043-2", setze(P + "//ram:AppliedTradeAllowanceCharge/ram:ChargeIndicator/udt:Indicator", "0"), nur="cii")
fall("PEPPOL-EN16931-R044", setze(P + "//ram:AppliedTradeAllowanceCharge/ram:ChargeIndicator/udt:Indicator", "true"), nur="cii")
fall("PEPPOL-EN16931-R044", setze(UP + "/cac:Price/cac:AllowanceCharge/cbc:ChargeIndicator", "true"), nur="ubl")
fall("PEPPOL-EN16931-R046", setze("BT-148", "200"))
fall("PEPPOL-EN16931-R053", kopie("BT-110"), nur="cii")
fall("PEPPOL-EN16931-R053", kopie(U + "/cac:TaxTotal[cac:TaxSubtotal]"), nur="ubl")
fall("PEPPOL-EN16931-R054", weg("BT-111"))
fall("PEPPOL-EN16931-R055", setze("BT-111", "-901.31"))
fall("PEPPOL-EN16931-R061", weg("BT-89"), basis="lastschrift")
fall("PEPPOL-EN16931-R101", setze(P + "/ram:SpecifiedLineTradeSettlement/ram:AdditionalReferencedDocument/ram:TypeCode", "916"), nur="cii")
fall("PEPPOL-EN16931-R101", setze(UP + "/cac:DocumentReference/cbc:DocumentTypeCode", "916"), nur="ubl")
fall("PEPPOL-EN16931-R110", datum("BT-134", "2018-03-01"))
fall("PEPPOL-EN16931-R111", datum("BT-135", "2018-05-31"))
fall("PEPPOL-EN16931-R120", setze("BT-129", "29"))
fall("PEPPOL-EN16931-R121", setze("BT-149", "0"))
fall("PEPPOL-EN16931-R130", setze("BT-150", "H87"))
