"""Wege für auswege_pruefen.py: je Erklärung jeder genannte Weg, den Fehler zu beheben.

ausweg(Codes, Name, Änderungen…, fehler=, basis=, nur=, statt=, hilft=, nennt=, teil=, dann=)
ohne(Codes, Grund) steht für Erklärungen mit mehreren Schritten, aber ohne zweiten Weg.
"""
KD = {"cii": V + "/ram:BuyerTradeParty", "ubl": U + "/cac:AccountingCustomerParty/cac:Party"}
STEUER_UBL = "<cac:PartyTaxScheme><cbc:CompanyID>{}</cbc:CompanyID><cac:TaxScheme><cbc:ID>{}</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>"
ZWEITER_STEUERBETRAG = {"cii": SUMME + "/ram:TaxTotalAmount[2]", "ubl": U + "/cac:TaxTotal[2]"}
GRUNDLAGE_E = {"cii": A + "/ram:ApplicableTradeTax[ram:CategoryCode='E']/ram:BasisAmount", "ubl": U + "/cac:TaxTotal/cac:TaxSubtotal[cac:TaxCategory/cbc:ID='E']/cbc:TaxableAmount"}


def ganz_weg(cii, ubl):
    """Entfernt alles, was da ist. Was fehlt, stört nicht."""
    def aendern(r):
        for e in r.wurzel.getroottree().xpath(cii if r.syntax == "cii" else ubl, namespaces=NS):
            e.getparent().remove(e)
    return aendern


def einfuegen(ort_cii, xml_cii, ort_ubl, xml_ubl, wo_cii="in", wo_ubl="in"):
    return lambda r: r.dazu(ort_cii, xml_cii, wo_cii) if r.syntax == "cii" else r.dazu(ort_ubl, xml_ubl, wo_ubl)


def einheit(wert):
    """Dieselbe Einheit für die Menge und alle Basismengen der Position."""
    def aendern(r):
        for menge in r.wurzel.getroottree().xpath("//ram:BilledQuantity | //ram:BasisQuantity | //cbc:InvoicedQuantity | //cbc:BaseQuantity", namespaces=NS):
            menge.set("unitCode", wert)
    return aendern


def art(feld, da):
    """Die Steuerart „VAT“ neben einer Kategorie entfernen oder ergänzen."""
    def aendern(r):
        daneben = "(" + FELDER[feld][r.syntax] + ")/.."
        if not da:
            r.weg(daneben + ("/ram:TypeCode" if r.syntax == "cii" else "/cac:TaxScheme"))
        elif r.syntax == "cii":
            r.dazu(feld, "<ram:TypeCode>VAT</ram:TypeCode>", "vor")
        else:
            r.dazu(daneben, "<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme>")
    return aendern


# --- Steuerkennungen ---------------------------------------------------------------------------
stnr_dazu = einfuegen(VK["cii"], '<ram:SpecifiedTaxRegistration><ram:ID schemeID="FC">123/456/7890</ram:ID></ram:SpecifiedTaxRegistration>',
                      VK["ubl"] + "/cac:PartyLegalEntity", STEUER_UBL.format("123/456/7890", "FC"), wo_ubl="vor")
vertreter_dazu = einfuegen(KD["cii"], '<ram:SellerTaxRepresentativeTradeParty><ram:Name>Vertreter</ram:Name><ram:PostalTradeAddress><ram:CountryID>DE</ram:CountryID></ram:PostalTradeAddress>'
                           '<ram:SpecifiedTaxRegistration><ram:ID schemeID="VA">DE123456789</ram:ID></ram:SpecifiedTaxRegistration></ram:SellerTaxRepresentativeTradeParty>',
                           U + "/cac:AccountingCustomerParty", "<cac:TaxRepresentativeParty><cac:PartyName><cbc:Name>Vertreter</cbc:Name></cac:PartyName><cac:PostalAddress><cac:Country><cbc:IdentificationCode>DE"
                           "</cbc:IdentificationCode></cac:Country></cac:PostalAddress>" + STEUER_UBL.format("DE123456789", "VAT") + "</cac:TaxRepresentativeParty>", "nach", "nach")
ust_weg = ganz_weg(VK["cii"] + "/ram:SpecifiedTaxRegistration[ram:ID/@schemeID='VA']", VK["ubl"] + "/cac:PartyTaxScheme[cac:TaxScheme/cbc:ID='VAT']")
kd_ust_weg = ganz_weg(KD["cii"] + "/ram:SpecifiedTaxRegistration", KD["ubl"] + "/cac:PartyTaxScheme")
kd_register_weg = ganz_weg(KD["cii"] + "/ram:SpecifiedLegalOrganization", KD["ubl"] + "/cac:PartyLegalEntity/cbc:CompanyID")
kd_ust_dazu = einfuegen(KD["cii"], '<ram:SpecifiedTaxRegistration><ram:ID schemeID="VA">FR12345678901</ram:ID></ram:SpecifiedTaxRegistration>', KD["ubl"] + "/cac:PartyLegalEntity", STEUER_UBL.format("FR12345678901", "VAT"), wo_ubl="vor")
kd_register_dazu = einfuegen(KD["cii"] + "/ram:Name", "<ram:SpecifiedLegalOrganization><ram:ID>HRB 1</ram:ID></ram:SpecifiedLegalOrganization>",
                             KD["ubl"] + "/cac:PartyLegalEntity/cbc:RegistrationName", "<cbc:CompanyID>HRB 1</cbc:CompanyID>", "nach", "nach")
KENNUNG_WEG = [steuerkennungen_weg()]
for kuerzel, stnr_genuegt in {**dict.fromkeys(("S", "Z", "E", "AE", "AF", "AG", "IG", "IP"), True), "G": False, "IC": False}.items():
    codes = " ".join(f"BR-{kuerzel}-0{n}" for n in (2, 3, 4))
    ausweg(codes, "USt-IdNr. des Verkäufers", ustidnr_dazu, fehler=KENNUNG_WEG)
    ausweg(codes, "USt-IdNr. eines Steuervertreters", vertreter_dazu, fehler=KENNUNG_WEG)
    ausweg(codes, "nur die Steuernummer", stnr_dazu, fehler=KENNUNG_WEG, hilft=stnr_genuegt)
ausweg("BR-IC-02 BR-IC-03 BR-IC-04", "USt-IdNr. des Käufers", kd_ust_dazu, fehler=[kd_ust_weg])
ausweg("BR-AE-02 BR-AE-03 BR-AE-04", "USt-IdNr. des Käufers", kd_ust_dazu, fehler=[kd_ust_weg, kd_register_weg])
ausweg("BR-AE-02 BR-AE-03 BR-AE-04", "Registernummer des Käufers", kd_register_dazu, fehler=[kd_ust_weg, kd_register_weg])
ausweg("BR-O-02 BR-O-03 BR-O-04", "USt-IdNr. weg, die Steuernummer bleibt", ust_weg)
ausweg("BR-DE-16", "USt-IdNr.", ustidnr_dazu)
ausweg("BR-DE-16", "Steuernummer", stnr_dazu)
ausweg("BR-DE-16", "Steuervertreter", vertreter_dazu)
NUR_UST_WEG = steuerkennungen_weg(nur_ust=True)
ausweg("BR-CO-26", "nur USt-IdNr.", weg("BT-29", "BT-30"), statt=True)
ausweg("BR-CO-26", "nur Registernummer", weg("BT-29"), NUR_UST_WEG, statt=True)
ausweg("BR-CO-26", "nur Lieferantennummer", weg("BT-30"), NUR_UST_WEG, statt=True)
ausweg("BR-CO-26", "nur Steuernummer", hilft=False)
for wert in ("DE123456789", "EL123456789"):
    ausweg("BR-CO-09", wert, setze("BT-31", wert), nennt=wert[:2])
ausweg("BR-CO-09", "Kleinbuchstaben", setze("BT-31", "de123456789"), hilft=False)
ausweg("BR-CO-09", "keine USt-IdNr.", ust_weg)
ausweg("BR-CO-09", "in UBL bleibt PartyTaxScheme leer stehen", weg("BT-31"), nur="ubl", hilft=False)

# --- Steuervertreter, Zahlungsempfänger, Anschriften ----------------------------------------------
ausweg("BR-18 BR-19 BR-20 BR-56", "Steuervertreter ganz weg", weg("BG-11"))
ausweg("BR-17", "Zahlungsempfänger ganz weg", weg("BG-10"))
# Eine einzige gleiche Angabe genügt, auch wenn alle anderen verschieden sind.
for syntax, feld, gleich in (("cii", "BT-59", setze("BT-59", "[Seller name]")), ("ubl", "BT-59", setze("BT-59", "[Seller trading name]")), ("ubl", "BT-60", setze("BT-60", "987654321")),
                             ("cii", "BT-60", dazu(V + "/ram:SellerTradeParty/*[1]", "<ram:ID>74</ram:ID>", "vor")), ("cii", "BT-61", setze("BT-61", "123456789"))):
    ausweg("BR-17", f"{feld} anders als beim Verkäufer", setze(feld, "Factoring 75"), fehler=[gleich], nur=syntax, ursache=feld)
ausweg("BR-57 BR-DE-10 BR-DE-11", "Lieferanschrift ganz weg", weg("BG-15"))
for code, feld in {"BR-09": "BT-40", "BR-11": "BT-55", "BR-20": "BT-69", "BR-57": "BT-80", "BR-CL-14": "BT-55", "BR-CL-15": "BT-159"}.items():
    ausweg(code, "DE", setze(feld, "DE"), statt=True, nennt="DE")
ausweg("BR-CL-14", "Kleinbuchstaben", setze("BT-55", "de"), hilft=False)

# --- Verweise und Attribute ---------------------------------------------------------------------
ausweg("BR-52", "Unterlage ganz weg", weg("BG-24"))
ausweg("BR-54", "Attribut ganz weg", weg("BG-32"))
ausweg("BR-55", "Verweis ganz weg", weg("BG-3"))
eigene_nummer = einfuegen(P + "/ram:SpecifiedTradeProduct/ram:Name", "<ram:SellerAssignedID>A-1</ram:SellerAssignedID>", UP + "/cac:Item/cbc:Name", "<cac:SellersItemIdentification><cbc:ID>A-1</cbc:ID></cac:SellersItemIdentification>", "vor", "nach")
artikelnummern_weg = ganz_weg("//ram:SpecifiedTradeProduct/ram:SellerAssignedID | //ram:SpecifiedTradeProduct/ram:GlobalID", "//cac:Item/cac:SellersItemIdentification | //cac:Item/cac:StandardItemIdentification")
ausweg("BR-64 BR-CL-21", "eigene Artikelnummer", artikelnummern_weg, eigene_nummer)

# --- Zeiträume und Fälligkeit --------------------------------------------------------------------
def beginn_oder_ende(gruppe, name, tag):
    def aendern(r):
        r.dazu(gruppe, f'<ram:{name}DateTime><udt:DateTimeString format="102">{tag.replace("-", "")}</udt:DateTimeString></ram:{name}DateTime>' if r.syntax == "cii" else f"<cbc:{name}Date>{tag}</cbc:{name}Date>")
    return aendern


for code, gruppe in (("BR-CO-19", "BG-14"), ("BR-CO-20", "BG-26")):
    ausweg(code, "nur Beginn", beginn_oder_ende(gruppe, "Start", "2018-04-01"))
    ausweg(code, "nur Ende", beginn_oder_ende(gruppe, "End", "2018-04-30"))
    ausweg(code, "Zeitraum ganz weg", weg(gruppe))
for name, orte in {"nur Lieferdatum": ("BG-14", "BG-26"), "nur Zeitraum der Rechnung": ("BT-72", "BG-26"), "nur Zeitraum je Position": ("BT-72", "BG-14")}.items():
    ausweg("BR-DE-TMP-32", name, weg(*orte), statt=True)
ausweg("BR-IC-11", "nur Lieferdatum", weg("BG-14"), statt=True)
ausweg("BR-IC-11", "nur Zeitraum", weg("BT-72"), statt=True)
ausweg("PEPPOL-EN16931-R110", "Beginn der Position ändern", datum("BT-134", "2018-04-02"))
ausweg("PEPPOL-EN16931-R110", "Beginn der Rechnung ändern", datum("BT-73", "2018-03-01"))
ausweg("PEPPOL-EN16931-R111", "Ende der Position ändern", datum("BT-135", "2018-04-29"))
ausweg("PEPPOL-EN16931-R111", "Ende der Rechnung ändern", datum("BT-74", "2018-05-31"))
ausweg("BR-CO-25", "nur Fälligkeitsdatum", weg("BT-20"), statt=True)
ausweg("BR-CO-25", "nur Zahlungsbedingungen", weg("BT-9"), setze("BT-20", "Zahlbar innerhalb von 14 Tagen"), statt=True)
STEUERTERMIN = {"cii": weg(A + "/ram:ApplicableTradeTax/ram:TaxPointDate"), "ubl": weg("BT-7")}
ausweg("BR-CO-03", "nur Datum", statt=True)
for syntax, codes in {"cii": ("5", "29", "72"), "ubl": ("3", "35", "432")}.items():
    ort = A + "/ram:ApplicableTradeTax/ram:DueDateTypeCode" if syntax == "cii" else U + "/cac:InvoicePeriod/cbc:DescriptionCode"
    ausweg("BR-CO-03", "nur Code", STEUERTERMIN[syntax], nur=syntax)
    for wert in codes:
        ausweg("BR-CL-06", wert, STEUERTERMIN[syntax], setze(ort, wert), nur=syntax, nennt=wert)
    for wert in {"5", "29", "72", "3", "35", "432"} - set(codes):
        ausweg("BR-CL-06", f"{wert} in der falschen Syntax", setze(ort, wert), nur=syntax, hilft=False)

# --- Datum, Kontakt und andere Pflichtangaben -------------------------------------------------------
ausweg("BR-03", "Datum angeben", datum("BT-2", "2018-04-13"), statt=True)
ausweg("BR-03", "Attribut format", attr("BT-2", "format", "102"), fehler=[attr("BT-2", "format", None)], nur="cii", nennt="102")
for code, beginn, ende in (("BR-29", "BT-73", "BT-74"), ("BR-30", "BT-134", "BT-135")):
    ausweg(code, "Ende ändern", datum(ende, "2018-04-30"))
    ausweg(code, "Attribut format", attr(ende, "format", "102"), fehler=[attr(ende, "format", None)], nur="cii", nennt="102")
KENNZEICHEN = "//ram:SpecifiedTradeAllowanceCharge[{}]/ram:ChargeIndicator"
ausweg("BR-66", "false beim Nachlass", dazu(A + "/ram:SpecifiedTradeAllowanceCharge[not(ram:ChargeIndicator)]/*[1]", "<ram:ChargeIndicator><udt:Indicator>false</udt:Indicator></ram:ChargeIndicator>", "vor"), nur="cii", nennt="false")
ausweg("BR-66", "true beim Zuschlag", dazu(A + "/ram:SpecifiedTradeAllowanceCharge[not(ram:ChargeIndicator)]/*[1]", "<ram:ChargeIndicator><udt:Indicator>true</udt:Indicator></ram:ChargeIndicator>", "vor"),
       fehler=[weg(A + "/ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator='true']/ram:ChargeIndicator")], nur="cii", nennt="true")
ausweg("BR-66", "nur eine Zahlungskarte", weg("(//cac:PaymentMeans)[position() > 1]"), nur="ubl")
ausweg("BR-DE-2", "allgemeine Angaben", setze("BT-41", "Buchhaltung"), setze("BT-42", "030 1234-0"), setze("BT-43", "rechnung@example.com"), statt=True)
ausweg("BR-DE-6", "Zentrale", setze("BT-42", "030 1234-0"), statt=True)
ausweg("BR-DE-6", "zwei Ziffern", setze("BT-42", "11"), statt=True, nennt="BR-DE-27", dann=("BR-DE-27",))
ausweg("BR-DE-7", "eine Adresse", setze("BT-43", "a@example.com"), statt=True)
ausweg("BR-DE-7", "zwei Adressen", setze("BT-43", "a@example.com, b@example.com"), statt=True, nennt="BR-DE-28", dann=("BR-DE-28",))
ausweg("BR-DE-14", "0 bei steuerfrei", statt=True, basis="E", nennt="0")
ausweg("BR-DE-14", "0 bei Reverse Charge", statt=True, basis="AE", nennt="0")
ausweg("BR-DE-19", "echte IBAN", setze("BT-84", "DE75512108001245126199"))
ausweg("BR-01", "Kennung", setze("BT-24", XR), statt=True, nennt=XR)
ausweg("BR-DE-21", "Kennung", setze("BT-24", XR), nennt=XR)
ausweg("BR-DE-17", "386 bleibt eine Warnung", setze("BT-3", "386"), hilft=False, nennt="386")
ausweg("BR-DE-27", "k. A.", setze("BT-42", "k. A."), hilft=False)
ausweg("BR-TMP-6", "2026-12-31", setze("BT-72", "2026-12-31"), nur="ubl", nennt="2026-12-31")
ausweg("BR-TMP-7", "20261231", setze("BT-72", "20261231"), nur="cii", nennt="20261231")
PROZESS = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"
ausweg("PEPPOL-EN16931-R001", "Prozess", setze("BT-23", PROZESS), statt=True, nennt=PROZESS)
for code, feld in {"PEPPOL-EN16931-R010": "BT-49", "PEPPOL-EN16931-R020": "BT-34"}.items():
    ausweg(code, "E-Mail-Adresse mit EM", setze(feld, "rechnung@example.com"), attr(feld, "schemeID", "EM"), statt=True, nennt="EM")


def dateinamen(r):
    """Zwei Anhänge mit eigenen Namen."""
    for nr, datei in enumerate(r.wurzel.getroottree().xpath("//ram:AttachmentBinaryObject | //cbc:EmbeddedDocumentBinaryObject", namespaces=NS), 1):
        datei.set("filename", f"Anlage-{nr}.pdf")


ausweg("BR-DE-22", "eigene Namen", dateinamen)

# --- Umsatzsteuer --------------------------------------------------------------------------------
for code, feld in {"BR-32": "BT-95", "BR-37": "BT-102", "BR-47": "BT-118", "BR-48": "BT-118", "BR-CO-17": "BT-118", "BR-CO-04": "BT-151"}.items():
    ausweg(code, "Steuerart ergänzen", art(feld, True), fehler=[art(feld, False)], nennt="VAT")
ausweg("BR-S-02", "Steuerart ergänzen", art("BT-151", True), fehler=[art("BT-151", False)], nur="ubl", nennt="VAT")
for code, feld in {"BR-47": "BT-118", "BR-CO-04": "BT-151"}.items():
    for wert in ("S", "E", "AE"):
        ausweg(code, wert, setze(feld, wert), statt=True, teil=True, nennt=wert)
for code, feld in {"BR-CL-17": "BT-95", "BR-CL-18": "BT-151"}.items():
    for wert in ("S", "Z", "E", "AE", "K", "G", "O", "L", "M", "B"):
        ausweg(code, wert, setze(feld, wert), teil=True, nennt=wert + " (")


def befreiung(name, wert):
    code = name == "Code"
    return einfuegen("BT-116", f"<ram:ExemptionReason{'Code' * code}>{wert}</ram:ExemptionReason{'Code' * code}>", "BT-119", f"<cbc:TaxExemptionReason{'Code' * code}>{wert}</cbc:TaxExemptionReason{'Code' * code}>", "vor", "nach")


for kuerzel, code, text in (("AE", "VATEX-EU-AE", "Steuerschuldnerschaft des Leistungsempfängers"), ("G", "VATEX-EU-G", "Ausfuhr außerhalb der EU"), ("IC", "VATEX-EU-IC", "Innergemeinschaftliche Lieferung"), ("O", "VATEX-EU-O", "Nicht steuerbar")):
    ausweg(f"BR-{kuerzel}-10", "nur Code", befreiung("Code", code), nennt=code)
    ausweg(f"BR-{kuerzel}-10", "nur Text", befreiung("Text", text))
ausweg("BR-E-10", "nur Code", befreiung("Code", "VATEX-EU-132"))
ausweg("BR-E-10", "nur Text", befreiung("Text", "Steuerfrei nach § 4 Nr. 14 UStG"))
for wert in ("VATEX-EU-AE", "VATEX-EU-IC"):
    ausweg("BR-CL-22", wert, setze("BT-121", wert), nennt=wert)
ausweg("BR-CL-22", "nur Text", weg("BT-121"), statt=True)
befreiung_weg = ganz_weg("//ram:ExemptionReason | //ram:ExemptionReasonCode", "//cbc:TaxExemptionReason | //cbc:TaxExemptionReasonCode")
ausweg("BR-S-10 BR-Z-10", "Befreiungsgrund weg", befreiung_weg)
ausweg("BR-S-10 BR-Z-10", "Kategorie E", setze("BT-118", "E"), teil=True, nennt="E (")

SAETZE = (("05", "BT-151", "BT-152"), ("06", "BT-95", "BT-96"), ("07", "BT-102", "BT-103"))
for nr, kat, satz in SAETZE:
    for kuerzel in ("E", "AE", "G", "IC", "Z"):
        ausweg(f"BR-{kuerzel}-{nr}", "Satz 0", setze(satz, "0"), nennt="0")
    for kuerzel in ("E", "G", "IC", "Z"):
        ausweg(f"BR-{kuerzel}-{nr}", "Kategorie S", setze(kat, "S"), setze(satz, "19"), teil=True, nennt="S")
    ausweg(f"BR-S-{nr}", "19", setze(satz, "19"), nennt="19")
    ausweg(f"BR-S-{nr}", "7", setze(satz, "7"), teil=True, nennt="7")
    for wert in ("E", "AE"):
        ausweg(f"BR-S-{nr}", "Kategorie " + wert, setze(kat, wert), setze(satz, "0"), teil=True, nennt=wert + " (")
    ausweg(f"BR-O-{nr}", "Satz weg", weg(satz))
    ausweg(f"BR-O-{nr}", "Satz 0", setze(satz, "0"), hilft=False)
    for kuerzel in ("AF", "AG", "IG", "IP"):
        ausweg(f"BR-{kuerzel}-{nr}", "Satz größer als 0", setze(satz, "7"), teil=True)
        # IGIC mit Satz 0 lehnt nur die Prüfung im CII-Format ab: dort heißt IGIC BR-AF und seit 1.3.17 BR-IP
        ausweg(f"BR-{kuerzel}-{nr}", "Satz 0", setze(satz, "0"), teil=True, nur="cii", hilft=kuerzel in ("AG", "IG"))
        ausweg(f"BR-{kuerzel}-{nr}", "Satz 0", setze(satz, "0"), teil=True, nur="ubl")
for kuerzel in ("E", "G", "IC", "O", "Z"):
    ausweg(f"BR-{kuerzel}-09", "Steuerbetrag 0", setze("BT-117", "0"))


def zeile_dazu(kategorie):
    """Eine Zeile der Aufschlüsselung mit einer Kategorie, die sonst nirgends vorkommt."""
    def aendern(r):
        r.kopie("BG-23")
        cii = r.syntax == "cii"
        zeile = f"({A}/ram:ApplicableTradeTax)[2]" if cii else f"({U}/cac:TaxTotal/cac:TaxSubtotal)[2]"
        for ort, wert in {"/ram:CategoryCode" if cii else "/cac:TaxCategory/cbc:ID": kategorie, "/ram:BasisAmount" if cii else "/cbc:TaxableAmount": "0", "/ram:CalculatedAmount" if cii else "/cbc:TaxAmount": "0",
                          "/ram:RateApplicablePercent" if cii else "/cac:TaxCategory/cbc:Percent": "19" if kategorie == "S" else "0"}.items():
            r.setze(zeile + ort, wert)
    return aendern


zeile_weg = ganz_weg(f"({A}/ram:ApplicableTradeTax)[2]", f"({U}/cac:TaxTotal/cac:TaxSubtotal)[2]")
# In CII melden diese Regeln eine ungenutzte Zeile, in UBL nur bei S, IGIC und IPSI.
for kuerzel, kategorie, syntax in (("AE", "AE", "cii"), ("E", "E", "cii"), ("G", "G", "cii"), ("IC", "K", "cii"), ("O", "O", "cii"), ("Z", "Z", "cii"), ("AF", "L", "ubl"), ("AG", "M", "ubl"), ("IG", "L", "ubl"), ("IP", "M", "ubl")):
    ausweg(f"BR-{kuerzel}-01", "ungenutzte Zeile weg", zeile_weg, fehler=[zeile_dazu(kategorie)], basis="S", nur=syntax)
ausweg("BR-S-01", "ungenutzte Zeile weg", zeile_weg, fehler=[zeile_dazu("S")], basis="E", nur="ubl")
ALLE_KATEGORIEN = ("BT-151", "BT-95", "BT-102", "BT-118")
for code in ("BR-46", "BR-48", "BR-CO-18"):
    ausweg(code, "0 bei steuerfrei", statt=True, basis="E", nennt="0")
ausweg("BR-48", "Kategorie O ohne Satz", setze("BT-118", "O"), fehler=[weg("BT-119"), setze("BT-118", "S")], basis="O", nennt="BR-DE-14", dann=("BR-DE-14",))
ausweg("BR-E-10", "Kategorie AE", *(setze(feld, "AE") for feld in ALLE_KATEGORIEN), befreiung("Code", "VATEX-EU-AE"), nennt="AE")
ausweg("BR-E-10", "Kleinunternehmer", befreiung("Text", "Kein Ausweis von Umsatzsteuer, da Kleinunternehmer gemäß § 19 UStG"))
for kuerzel in ("AF", "AG", "IG", "IP"):
    ausweg(f"BR-{kuerzel}-10", "Befreiungsgrund weg", befreiung_weg)
for nr in ("02", "03", "04", "11", "12", "13", "14"):
    if nr > "10":
        ausweg(f"BR-O-{nr}", "eigene Rechnung", statt=True)
    # Die Grundrechnung hat eine USt-IdNr. Bei Kategorie O ist sie der Fehler, bei E und AE nötig.
    # Nur in der Aufschlüsselung steht auch bei O schon ein Steuersatz.
    for wert in ("E", "AE"):
        ausweg(f"BR-O-{nr}", "überall " + wert, *(setze(feld, wert) for feld in ALLE_KATEGORIEN), *(satz_dazu(feld) for feld in ALLE_KATEGORIEN[:3]), statt=True, teil=nr < "10", nennt=wert + " (")
for kuerzel, kategorie, andere in (("E", "E", "Z"), ("AE", "AE", "E"), ("G", "G", "E"), ("IC", "K", "E"), ("O", "O", "E"), ("Z", "Z", "E")):
    for feld in ("BT-95", "BT-102"):
        ausweg(f"BR-{kuerzel}-08", f"{feld} mit derselben Kategorie", setze(feld, kategorie), fehler=[setze(feld, andere)], nennt=feld)
    ausweg(f"BR-{kuerzel}-08", "Kategorie der Position", setze("BT-151", kategorie), fehler=[setze("BT-151", andere)], nennt="BT-151")
for feld in ("BT-96", "BT-103"):
    ausweg("BR-S-08", f"{feld} mit demselben Satz", setze(feld, "19"), basis="S", fehler=[setze(feld, "7")], nennt=feld)
# Ein falscher Satz oder eine falsche Kategorie in der Position: Oft meldet sich nur die Regel zur Bemessungsgrundlage.
ausweg("BR-S-08", "Kategorie der Position", setze("BT-151", "S"), setze("BT-152", "19"), basis="standard", fehler=[setze("BT-151", "E"), setze("BT-152", "0")], nennt="BT-151")
for code, basis, satz in (("BR-S-08", "S", "19"), ("BR-IG-08", "L", "7"), ("BR-IP-08", "M", "4"), ("BR-AF-08", "L", "7"), ("BR-AG-08", "M", "4")):
    ausweg(code, "Steuersatz der Position", setze("BT-152", satz), basis=basis, nur=None if basis == "S" else "ubl", fehler=[setze("BT-152", "3")], nennt="BT-152")


def zwei_saetze(grundlage_7, steuer_7, grundlage_19="4733.75", steuer_19="899.41"):
    """Zuschlag von 10 mit 7 %, alles andere mit 19 %. Ohne grundlage_7 fehlt die Zeile für 7 %."""
    def aendern(r):
        cii = r.syntax == "cii"
        r.setze("BT-103", "7")
        zeile = f"({A}/ram:ApplicableTradeTax)" if cii else f"({U}/cac:TaxTotal/cac:TaxSubtotal)"
        felder = ("/ram:BasisAmount", "/ram:CalculatedAmount", "/ram:RateApplicablePercent") if cii else ("/cbc:TaxableAmount", "/cbc:TaxAmount", "/cac:TaxCategory/cbc:Percent")
        werte = [(grundlage_19, steuer_19, "19")]
        if grundlage_7:
            r.kopie("BG-23")
            ganz_weg(f"({A}/ram:ApplicableTradeTax)[2]/ram:TaxPointDate", "/..")(r)  # darf nur einmal vorkommen
            werte.append((grundlage_7, steuer_7, "7"))
        for nr, angaben in enumerate(werte, 1):
            for feld, wert in zip(felder, angaben):
                r.setze(f"{zeile}[{nr}]{feld}", wert)
        steuer = sum(int(w[1].replace(".", "")) for w in werte)
        for feld, betrag in (("BT-110", steuer), ("BT-112", 474375 + steuer), ("BT-115", 474375 + steuer)):
            r.setze(feld, f"{betrag // 100}.{betrag % 100:02}")
    return aendern


RICHTIG_GETEILT = zwei_saetze("10", "0.70")
ausweg("BR-S-08", "Grundlage je Steuersatz", RICHTIG_GETEILT, statt=True, basis="S", fehler=[zwei_saetze("20", "1.40", "4723.75", "897.51")])
ausweg("BR-S-08", "eigene Zeile für 7 %", RICHTIG_GETEILT, statt=True, basis="S", fehler=[zwei_saetze(None, None, "4743.75", "901.31")])
ausweg("BR-S-09", "Steuerbetrag je Zeile", RICHTIG_GETEILT, statt=True, basis="S", fehler=[zwei_saetze("10", "1.90")])
ausweg("BR-B-01", "Kategorie S", *(setze(feld, "S") for feld in ("BT-151", "BT-95", "BT-102", "BT-118")), teil=True, nennt="S (")

# --- Beträge und Gründe --------------------------------------------------------------------------
for codes, text, code, beispiel, nummer in (("BR-33 BR-CO-21", "BT-97", "BT-98", "Rabatt", "95"), ("BR-38 BR-CO-22", "BT-104", "BT-105", "Versandkosten", "FC"),
                                            ("BR-42 BR-CO-23", "BT-139", "BT-140", "Rabatt", "95"), ("BR-44 BR-CO-24", "BT-144", "BT-145", "Verpackung", "FC")):
    ausweg(codes, "nur Text", weg(code), setze(text, beispiel), statt=True)
    ausweg(codes, "nur Code", weg(text), setze(code, nummer), statt=True)
ausweg("BR-CL-19", "95", setze("BT-98", "95"), nennt="95")
ausweg("BR-CL-19", "nur Text", weg("BT-98"))
ausweg("BR-CL-20", "FC", setze("BT-105", "FC"), nennt="FC")
ausweg("BR-CL-20", "nur Text", weg("BT-105"))


def ohne_gruppe(gruppe, grundlage, netto, brutto):
    """Rechnung ganz ohne Nachlass bzw. Zuschlag, aber das Summenfeld steht noch auf 10."""
    def aendern(r):
        r.weg(gruppe)
        r.setze(GRUNDLAGE_E[r.syntax], grundlage)
        r.setze("BT-109", netto)
        r.setze("BT-112", brutto)
        r.setze("BT-115", brutto)
    return [aendern]


for code, feld, falsch in (("BR-CO-11", "BT-107", ohne_gruppe("BG-20", "10", "4753.75", "5655.06")), ("BR-CO-12", "BT-108", ohne_gruppe("BG-21", "-10", "4733.75", "5635.06"))):
    ausweg(code, "Summenfeld weg", weg(feld), fehler=falsch)
    ausweg(code, "Summenfeld 0", setze(feld, "0"), fehler=falsch, nennt="0")
bruttopreis_weg = ganz_weg(P + "//ram:GrossPriceProductTradePrice", UP + "/cac:Price/cac:AllowanceCharge")
ausweg("BR-CO-13", "Nachlass eintragen", statt=True, fehler=[weg("BG-20", "BT-107")])
ausweg("BR-CO-13", "Zuschlag eintragen", statt=True, fehler=[weg("BG-21", "BT-108")])
STEUERBETRAG = {"cii": SUMME + "/ram:TaxTotalAmount", "ubl": U + "/cac:TaxTotal"}
ausweg("BR-CO-15", "Währung angeben", statt=True, fehler=[attr("BT-110", "currencyID", None)], nennt="currencyID")
for syntax, ort in STEUERBETRAG.items():
    ausweg("BR-CO-15", "nur einmal", weg(ort + "[2]"), fehler=[kopie(ort + "[1]")], nur=syntax)
# Nennt der Betrag eine andere Währung als BT-5, ist er zwar da, aber die Regel findet ihn nicht.
for syntax, ort, codes in (("cii", SUMME + "/ram:TaxTotalAmount[1]", "BR-CO-15 PEPPOL-EN16931-R054"), ("ubl", U + "/cac:TaxTotal[1]/cbc:TaxAmount", "BR-CO-15 PEPPOL-EN16931-R055")):
    ausweg(codes, "Währung wie BT-5", attr(ort, "currencyID", "USD"), fehler=[setze("BT-5", "USD")], nur=syntax, basis="S", nennt="currencyID", ursache="BT-5")
for syntax, ort in ZWEITER_STEUERBETRAG.items():
    ausweg("PEPPOL-EN16931-R055", "Währung wie BT-6", attr(ort + ("" if syntax == "cii" else "/cbc:TaxAmount"), "currencyID", "USD"), fehler=[setze("BT-6", "USD")], nur=syntax, basis="S", nennt="BT-6", ursache="BT-6")
gerundet = [setze("BT-112", "5645"), setze("BT-115", "5645")]
rundung = einfuegen(SUMME + "/ram:GrandTotalAmount", "<ram:RoundingAmount>-0.06</ram:RoundingAmount>", U + "/cac:LegalMonetaryTotal/cbc:PayableAmount", '<cbc:PayableRoundingAmount currencyID="EUR">-0.06</cbc:PayableRoundingAmount>', "vor", "vor")
rundung_weg = ganz_weg("//ram:RoundingAmount", "//cbc:PayableRoundingAmount")
ausweg("BR-CO-15", "Rundung als BT-114", setze("BT-112", "5645.06"), rundung_weg, rundung, fehler=gerundet, nennt="BT-114")
ausweg("BR-CO-16", "Anzahlung als bereits gezahlt", setze("BT-113", "1000"), fehler=[setze("BT-115", "4645.06")])
ausweg("BR-CO-16", "Skonto nur in den Zahlungsbedingungen", setze("BT-115", "5645.06"), setze("BT-20", "#SKONTO#TAGE=14#PROZENT=2.00#\n"), fehler=[setze("BT-115", "5532.16")])
ausweg("PEPPOL-EN16931-R120", "Betrag neu berechnen", setze("BT-131", "4743.75"), fehler=[setze("BT-131", "4700")])
ausweg("PEPPOL-EN16931-R120", "Preis nicht runden", setze("BT-146", "158.125"), fehler=[setze("BT-146", "158.13")])
ausweg("BR-DEC-23", "nur der Nettopreis mit mehr Stellen", bruttopreis_weg, setze("BT-146", "158.12501"), statt=True, nennt="BT-146")
bezahlt = [setze("BT-113", "5645.06"), setze("BT-115", "0")]
ausweg("BR-15", "0, wenn alles bezahlt ist", *bezahlt, statt=True, nennt="0")
ausweg("BR-DE-24-a", "mit Karte bezahlt", *bezahlt, statt=True)


def pauschal(r):
    """Eine Position mit Menge 1 und Einheit „pauschal“ (LS)."""
    bruttopreis_weg(r)
    r.setze("BT-129", "1")
    r.setze("BT-146", "4743.75")
    einheit("LS")(r)


ausweg("BR-16 BR-22", "Pauschalbetrag", pauschal, statt=True, nennt="1")


def kostenlos(preis):
    """Zweite Position ohne Berechnung."""
    def aendern(r):
        r.kopie("BG-25")
        cii = r.syntax == "cii"
        z = ("(" + P + ")" if cii else "(" + UP + ")") + "[2]"
        for feld in ("SpecifiedTradeAllowanceCharge", "GrossPriceProductTradePrice") if cii else ("AllowanceCharge",):
            r.weg(z + "//*[local-name()='" + feld + "']")
        r.setze(z + ("//ram:LineID" if cii else "/cbc:ID"), "2")
        r.setze(z + ("//ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount" if cii else "/cbc:LineExtensionAmount"), "0")
        ort = z + ("//ram:NetPriceProductTradePrice/ram:ChargeAmount" if cii else "/cac:Price/cbc:PriceAmount")
        r.setze(ort, preis) if preis else r.weg(ort)
    return aendern


ausweg("BR-26", "kostenlose Position mit Preis 0", kostenlos("0"), statt=True, fehler=[kostenlos(None)], nennt="0")
ausweg("BR-27", "Menge negativ statt Preis", setze("BT-146", "158.125"), setze("BT-129", "-30"), teil=True)
ausweg("BR-28", "Bruttopreis weg", weg("BT-148"))
ausweg("PEPPOL-EN16931-R040", "Betrag neu berechnen", setze("BT-92", "10"))
ausweg("PEPPOL-EN16931-R040", "Grundbetrag und Prozentsatz weg", weg("BT-93", "BT-94"), fehler=[setze("BT-93", "200")])
ausweg("PEPPOL-EN16931-R041", "Prozentsatz weg", weg("BT-94"))
ausweg("PEPPOL-EN16931-R042", "Grundbetrag weg", weg("BT-93"))
ausweg("PEPPOL-EN16931-R046", "Bruttopreis ganz weg", bruttopreis_weg)
ausweg("PEPPOL-EN16931-R046", "Nettopreis neu berechnen", setze("BT-146", "190"), teil=True)
preiszuschlag = {"cii": P + "//ram:AppliedTradeAllowanceCharge", "ubl": UP + "/cac:Price/cac:AllowanceCharge"}
ausweg("PEPPOL-EN16931-R044", "in den Preis einrechnen", weg(preiszuschlag["cii"]), setze("BT-148", "158.125"), nur="cii")
ausweg("PEPPOL-EN16931-R044", "in den Preis einrechnen", weg(preiszuschlag["ubl"]), nur="ubl")
for syntax, kennzeichen in {"cii": "/ram:ChargeIndicator/udt:Indicator", "ubl": "/cbc:ChargeIndicator"}.items():
    ausweg("PEPPOL-EN16931-R044", "false", setze(preiszuschlag[syntax] + kennzeichen, "false"), nur=syntax, nennt="false")
nachlass = {"PEPPOL-EN16931-R043": U + "/cac:AllowanceCharge[1]/cbc:ChargeIndicator", "PEPPOL-EN16931-R043-1": A + "/ram:SpecifiedTradeAllowanceCharge[1]/ram:ChargeIndicator/udt:Indicator"}
for code, ort in nachlass.items():
    for wert in ("true", "false"):
        ausweg(code, wert, setze(ort, wert), teil=wert == "false", nennt=wert)
    ausweg(code, "0", setze(ort, "0"), hilft=False, nennt="0")
ausweg("PEPPOL-EN16931-R043-2", "false", setze(preiszuschlag["cii"] + "/ram:ChargeIndicator/udt:Indicator", "false"), nennt="false")
ausweg("PEPPOL-EN16931-R121", "1", setze("BT-149", "1"), nennt="1")
BRUTTOMENGE = P + "//ram:GrossPriceProductTradePrice/ram:BasisQuantity"
ausweg("PEPPOL-EN16931-R121", "auch beim Bruttopreis", setze(BRUTTOMENGE, "1"), fehler=[setze(BRUTTOMENGE, "0")], nur="cii")
ausweg("PEPPOL-EN16931-R130", "auch beim Bruttopreis", einheit("XPP"), fehler=[attr(BRUTTOMENGE, "unitCode", "H87")], nur="cii")

# --- Währungen -----------------------------------------------------------------------------------
zweiter_betrag_weg = ganz_weg(ZWEITER_STEUERBETRAG["cii"], ZWEITER_STEUERBETRAG["ubl"])
ausweg("BR-05 BR-CL-04", "EUR", setze("BT-5", "EUR"), statt=True, nennt="EUR")
ausweg("BR-CL-04", "Kleinbuchstaben", setze("BT-5", "eur"), hilft=False)
for syntax, ort in {"cii": SUMME + "/ram:TaxTotalAmount[1]", "ubl": U + "/cac:TaxTotal[1]/cbc:TaxAmount"}.items():
    ausweg("BR-CL-03", "EUR", attr(ort, "currencyID", "EUR"), fehler=[attr(ort, "currencyID", "EURO")], nur=syntax, nennt="EUR")
    ausweg("BR-CL-03", "Kleinbuchstaben", attr(ort, "currencyID", "eur"), fehler=[attr(ort, "currencyID", "EURO")], nur=syntax, hilft=False)
for feld in ("BT-131", "BT-115"):
    ausweg("BR-CL-03", "auch an anderen Beträgen", attr(feld, "currencyID", "EUR"), fehler=[attr(feld, "currencyID", "EURO")], nur="ubl")
ausweg("BR-CL-05", "gültiger Code", setze("BT-6", "GBP"))
ausweg("BR-CL-05 PEPPOL-EN16931-R005", "zweite Währung weg", weg("BT-6"), zweiter_betrag_weg)
ausweg("BR-53", "zweite Währung weg", weg("BT-6"))
ausweg("PEPPOL-EN16931-R054", "zusätzlichen Betrag weg", zweiter_betrag_weg, fehler=[weg("BT-6")])
ausweg("PEPPOL-EN16931-R054", "Aufschlüsselung ergänzen", statt=True, basis="standard", fehler=[weg("BG-23")], nur="ubl", ursache="BG-23")
ausweg("BR-DEC-15", "Betrag angeben", statt=True, fehler=[weg("BT-111")], nur="cii")
ausweg("BR-DEC-15", "Abrechnungswährung weg", weg("BT-6"), fehler=[weg("BT-111")], nur="cii")

# --- Codelisten ----------------------------------------------------------------------------------
for wert in ("380", "381", "384"):
    for syntax in ("cii",) if wert == "381" else ("cii", "ubl"):  # 381 gehört in UBL in das Dokument CreditNote
        ausweg("BR-04 BR-CL-01", wert, setze("BT-3", wert), statt=True, nur=syntax, nennt=wert)
ausweg("BR-CL-01", "381 in einer UBL-Rechnung", setze("BT-3", "381"), nur="ubl", hilft=False, nennt="381")
for wert in ("326", "380", "381", "384", "389", "875", "876", "877"):
    ausweg("BR-DE-17", wert, setze("BT-3", wert), teil=wert == "381", nennt=wert)
for wert in ("H87", "HUR", "LS"):
    ausweg("BR-23 BR-CL-23", wert, einheit(wert), statt=True, nennt=wert)
for wert in ("Stk", "Std", "pcs", "hrs"):
    ausweg("BR-CL-23", wert, einheit(wert), hilft=False)
bezugsart = {"cii": P + "//ram:ReferenceTypeCode"}
ausweg("BR-CL-07", "Code aus UNTDID 1153", setze(bezugsart["cii"], "AAA"), nur="cii")
ausweg("BR-CL-07", "Schema weg", weg(bezugsart["cii"]), nur="cii")
ausweg("BR-CL-07", "Code aus UNTDID 1153", attr("BT-128", "schemeID", "AAA"), nur="ubl")
ausweg("BR-CL-07", "Schema weg", attr("BT-128", "schemeID", None), nur="ubl")
ausweg("BR-CL-08", "AAI", setze("BT-21", "AAI"), nur="cii", nennt="AAI")
ausweg("BR-CL-08", "Code weg", weg("BT-21"), nur="cii")
ausweg("BR-CL-08", "#AAI#", setze("BT-21", "#AAI#Bemerkung"), nur="ubl", nennt="#AAI#")
ausweg("BR-CL-08", "Code weg", setze("BT-21", "Bemerkung"), nur="ubl")
EXTENSION = ("XR01", "XR02", "XR03")
for code, extension, feld, attribut, wert in (("BR-CL-10", "BR-DEX-04", "BT-29", "schemeID", "0088"), ("BR-CL-11", "BR-DEX-05", "BT-30", "schemeID", None), ("BR-CL-21", "BR-DEX-06", "BT-157", "schemeID", "0160"),
                                              ("BR-CL-25", "BR-DEX-07", "BT-34", "schemeID", "EM"), ("BR-CL-26", "BR-DEX-08", "BT-71", "schemeID", "0088")):
    ausweg(f"{code} {extension}", wert or "0002", attr(feld, attribut, wert or "0002"), nennt=wert)
    for zusatz in EXTENSION:
        ausweg(code, zusatz + " ohne Extension", attr(feld, attribut, zusatz), hilft=False)
        ausweg(extension, zusatz, attr(feld, attribut, zusatz), nennt=zusatz, dann=(code,))
ausweg("BR-CL-25", "9930", attr("BT-34", "schemeID", "9930"), nennt="9930")
ausweg("BR-CL-10", "ohne Schema", attr("BT-29", "schemeID", None))
ausweg("BR-CL-11 BR-DEX-05", "ohne Schema", attr("BT-30", "schemeID", None))
for party, bt in ((VK["cii"], "BT-29"), (KD["cii"], "BT-46")):  # in CII trifft die Regel jedes Element ID mit Schema
    for wert in ("0088", None):
        ausweg("BR-CL-11 BR-DEX-05", f"{bt}: {wert or 'ohne Schema'}", attr(party + "/ram:ID", "schemeID", wert), nur="cii", ursache=bt,
               fehler=[ganz_weg(party + "/ram:ID", party), dazu(party + "/*[1]", '<ram:ID schemeID="GLN">4000001123452</ram:ID>', "vor")])
ausweg("BR-62", "EM", attr("BT-34", "schemeID", "EM"), nennt="EM")
ausweg("BR-63", "EM", attr("BT-49", "schemeID", "EM"), nennt="EM")
ausweg("BR-64", "0160", attr("BT-157", "schemeID", "0160"), nennt="0160")
ausweg("BR-65 BR-CL-13", "STI", attr("BT-158", "listID", "STI"), nennt="STI")
for wert in ("application/pdf", "image/png", "image/jpeg", "text/csv", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/vnd.oasis.opendocument.spreadsheet"):
    ausweg("BR-CL-24 BR-DEX-01", wert, attr("BT-125", "mimeCode", wert), nennt=wert)
ausweg("BR-DEX-01", "application/xml", attr("BT-125", "mimeCode", "application/xml"), nennt="application/xml", dann=("BR-CL-24",))
ausweg("BR-CL-24", "application/xml ohne Extension", attr("BT-125", "mimeCode", "application/xml"), hilft=False, nennt="application/xml")
ausweg("BR-CL-24 BR-DEX-01", "image/jpg", attr("BT-125", "mimeCode", "image/jpg"), hilft=False, nennt="image/jpg")
ausweg("BR-DEX-01", "text/xml", attr("BT-125", "mimeCode", "text/xml"), hilft=False, nennt="text/xml")

# --- Zahlung -------------------------------------------------------------------------------------
lastschrift_weg = ganz_weg("//ram:PayerPartyDebtorFinancialAccount | //ram:DirectDebitMandateID | //ram:CreditorReferenceID", "//cac:PaymentMandate | //cac:PartyIdentification[cbc:ID/@schemeID='SEPA']")
karte_weg = ganz_weg("//ram:ApplicableTradeSettlementFinancialCard", "//cac:CardAccount")
konto_dazu = einfuegen(A + "/ram:SpecifiedTradeSettlementPaymentMeans", KONTO["cii"], U + "/cac:PaymentMeans", KONTO["ubl"])
ausweg("BR-49 BR-CL-16", "58", setze("BT-81", "58"), statt=True, nennt="58")
ausweg("BR-49 BR-CL-16", "59", basis="lastschrift", statt=True, nennt="59")
ausweg("BR-CL-16", "10", setze("BT-81", "10"), weg("BG-17"), statt=True, nennt="10")
for wert in ("58", "30"):
    ausweg("BR-DE-1", wert, setze("BT-81", wert), statt=True, nennt=wert)
ausweg("BR-DE-1", "10", setze("BT-81", "10"), weg("BG-17"), statt=True, nennt="10")
ausweg("BR-61", "andere Zahlungsart", setze("BT-81", "10"), ganz_weg("//ram:PayeePartyCreditorFinancialAccount | //ram:PayeeSpecifiedCreditorFinancialInstitution", "//cac:PayeeFinancialAccount"))
ausweg("BR-DE-23-b", "Kartendaten weg", karte_weg)
ausweg("BR-DE-23-b", "auf Lastschrift umstellen", setze("BT-81", "59"), basis="lastschrift", fehler=[setze("BT-81", "58"), konto_dazu], statt=True, nennt="59")
ausweg("BR-DE-24-a", "letzte vier Ziffern", statt=True)
for bank in ("PayerSpecifiedDebtorFinancialInstitution", "PayeeSpecifiedCreditorFinancialInstitution"):  # schon der BIC allein löst in CII den Fehler aus
    ausweg("BR-DE-25-b", bank + " weg", ganz_weg("//ram:" + bank, "//ram:" + bank), basis="lastschrift", nur="cii", nennt=bank, ursache="BIC",
           fehler=[dazu(A + "/ram:SpecifiedTradeSettlementPaymentMeans", f"<ram:{bank}><ram:BICID>COBADEFFXXX</ram:BICID></ram:{bank}>")])
# In CII stehen die drei Lastschriftangaben an verschiedenen Stellen, und jede einzelne zählt schon.
for feld, da in (("BT-90", dazu(A + "/*[1]", "<ram:CreditorReferenceID>DE98ZZZ09999999999</ram:CreditorReferenceID>", "vor")),
                 ("BT-91", dazu("BG-17", "<ram:PayerPartyDebtorFinancialAccount><ram:IBANID>DE75512108001245126199</ram:IBANID></ram:PayerPartyDebtorFinancialAccount>", "vor"))):
    ausweg("BR-DE-23-b " + ("BR-DE-31" if feld == "BT-90" else "BR-DE-30"), f"einzige Lastschriftangabe {feld} weg", weg(feld), basis="standard", fehler=[da], nur="cii", ursache=feld)
ausweg("BR-DE-24-b", "einzige Lastschriftangabe BT-90 weg", weg("BT-90"), basis="karte", fehler=[dazu(A + "/*[1]", "<ram:CreditorReferenceID>DE98ZZZ09999999999</ram:CreditorReferenceID>", "vor")], nur="cii", ursache="BT-90")
ausweg("BR-DE-30 BR-DE-31 PEPPOL-EN16931-R061", "auf Überweisung umstellen", lastschrift_weg, setze("BT-81", "58"), konto_dazu, nennt="58 (")


def verschachteln(r):
    """Die erste Unterposition bekommt sich selbst als Unterposition."""
    unter = r.wurzel.getroottree().xpath(f"({UNTER})[1]", namespaces=NS)[0]
    unter.append(copy.deepcopy(unter))


ERSTE_UNTER = f"{U}/cac:InvoiceLine[1]/cac:SubInvoiceLine[1]/cbc:LineExtensionAmount"
for ort, wert, hilft in ((ERSTE_UNTER, "4000", True), (f"{U}/cac:InvoiceLine[1]/cbc:LineExtensionAmount", "4643.75", False)):  # nur die Hauptposition neu zu berechnen genügt nicht
    ausweg("BR-DEX-02", f"{'Unterposition' if hilft else 'nur Position'} neu berechnet", setze(ort, wert), nur="ubl", hilft=hilft, fehler=[verschachteln, setze(ERSTE_UNTER, "3900")])
ausweg("BR-DEX-10 BR-DEX-11 BR-DEX-12", "Zahlung eines Dritten ganz weg", weg("BG-DEX-09"), setze("BT-115", "5645.06"))

# --- XRechnung -----------------------------------------------------------------------------------
ausweg("BR-DE-5", "Abteilung", setze("BT-41", "Buchhaltung"), statt=True)
ausweg("BR-DE-5", "Abteilung in DepartmentName", weg("BT-41"), dazu(VK["cii"] + "/ram:DefinedTradeContact", "<ram:DepartmentName>Buchhaltung</ram:DepartmentName>"), statt=True, nur="cii")
for wert in ("04011000-12345-34", "Bestellung 4711"):
    ausweg("BR-DE-15", wert, setze("BT-10", wert), statt=True)
ausweg("BR-DE-27", "drei Ziffern", setze("BT-42", "110"))
ausweg("BR-DE-27", "zwei Ziffern", setze("BT-42", "11"), hilft=False)
ausweg("BR-DE-28", "eine Adresse", setze("BT-43", "a@example.com"))
ausweg("BR-DE-28", "zwei Adressen", setze("BT-43", "a@example.com, b@example.com"), hilft=False)
for wert in ("#SKONTO#TAGE=14#PROZENT=2.00#", "#SKONTO#TAGE=14#PROZENT=2.00#BASISBETRAG=252.94#"):
    ausweg("BR-DE-18", wert, setze("BT-20", wert + "\n"), nennt=wert)
    ausweg("BR-DE-18", wert + " ohne Zeilenumbruch", setze("BT-20", wert), hilft=False)
for name, wert in {"Kleinbuchstaben": "#Skonto#Tage=14#Prozent=2.00#", "Leerzeichen": "#SKONTO# TAGE=14#PROZENT=2.00#", "Komma": "#SKONTO#TAGE=14#PROZENT=2,00#", "eine Nachkommastelle": "#SKONTO#TAGE=14#PROZENT=2.0#"}.items():
    ausweg("BR-DE-18", name, setze("BT-20", wert + "\n"), hilft=False)
ausweg("BR-DE-CVD-01 BR-DE-CVD-03", "normale Kennung", setze("BT-24", XR))
ausweg("BR-DE-CVD-02", "normale Kennung", setze("BT-24", XR), fehler=[ganz_weg(V + "/ram:AdditionalReferencedDocument[ram:TypeCode='50']", U + "/cac:OriginatorDocumentReference")])
ausweg("BR-DE-CVD-03 BR-TMP-CVD-01", "CVD", attr("BT-158", "listID", "CVD"), nennt="CVD")
ausweg("BR-TMP-CVD-01", "Code aus UNTDID 7143", attr("BT-158", "listID", "STI"), teil=True)
for wert in ("M1", "M2", "M3", "N1", "N2", "N3"):
    ausweg("BR-DE-CVD-04", wert, setze("BT-158", wert), nennt=wert)
for wert in ("clean", "zero-emission", "other"):
    ausweg("BR-DE-CVD-05", wert, setze("BT-161", wert), nennt=wert)
ausweg("BR-TMP-2", "mit https:", setze("BT-124", "https://www.example.com/anlage.pdf"), nennt="https:")
ausweg("BR-TMP-2", "Feld weg", weg("BT-124"))

# --- Peppol --------------------------------------------------------------------------------------
ausweg("PEPPOL-EN16931-R008", "füllen", setze("BT-12", "V-1"))
ausweg("PEPPOL-EN16931-R008", "weglassen", weg("BT-12"))
ausweg("PEPPOL-EN16931-R008", "nur Leerzeichen", setze("BT-12", "  "), hilft=False)
ausweg("PEPPOL-EN16931-R008", "Leerzeichen gelöscht", setze("BT-12", ""), fehler=[setze("BT-12", "  ")], hilft=False)
ausweg("PEPPOL-EN16931-R008", "Element mit Leerzeichen weggelassen", weg("BT-12"), fehler=[setze("BT-12", "  ")])
bezug = {"cii": P + "/ram:SpecifiedLineTradeSettlement/ram:AdditionalReferencedDocument", "ubl": UP + "/cac:DocumentReference"}
for syntax, dokumentart in {"cii": "/ram:TypeCode", "ubl": "/cbc:DocumentTypeCode"}.items():
    ausweg("PEPPOL-EN16931-R101", "130", setze(bezug[syntax] + dokumentart, "130"), nur=syntax, nennt="130")
    ausweg("PEPPOL-EN16931-R101", "aus der Position entfernen", weg(bezug[syntax]), nur=syntax)

# --- Nur ein Weg -----------------------------------------------------------------------------------
ohne("BR-07 BR-25", "„oder“ verbindet nur zwei Bezeichnungen für dieselbe Angabe")
ohne("BR-CO-05 BR-CO-06 BR-CO-07 BR-CO-08 BR-CO-27", "ungeprüft: Diese Regeln schlagen in der amtlichen Prüfung nie an")
ohne("BR-DEC-01 BR-DEC-05 BR-DEC-19 BR-DEC-20 BR-DEC-24 BR-DEC-27 BR-DEX-13", "Der zweite Schritt ist die Folge des ersten: runden, dann neu rechnen")
