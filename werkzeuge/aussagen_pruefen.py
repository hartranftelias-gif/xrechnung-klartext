#!/usr/bin/env python3
"""Stimmen die Erklärungen auch dann, wenn ein Feld fehlt oder leer ist?

Viele Regeln schlagen nicht nur bei einem falschen Wert an, sondern auch ohne Wert. Dieses
Skript entfernt und leert in jeder fehlerfreien Rechnung jedes Feld einmal und lässt das
Ergebnis amtlich prüfen. Erscheint dabei ein Code, der das Feld nennt, muss seine Erklärung
diesen Fall abdecken. Dasselbe geschieht mit jedem Attribut (fehlt, leer, falsch): Der Text
muss dann auch das Attribut nennen, oder es steht als Bedingung im Pfad des Feldes.
Auch Elemente ohne Feldnummer (z. B. die Steuerart neben der Kategorie) kommen dran: Von den
gemeldeten Codes muss mindestens einer das Element nennen (PEPPOL-EN16931-R008 nennt leere).
Dauer: etwa sieben Minuten.

Aufruf: python3 -I werkzeuge/aussagen_pruefen.py <arbeitsverzeichnis> [ältere CEN-Fassung, z. B. 1.3.16]
"""
import copy
import glob
import json
import os
import re
import sys
import tempfile

from lxml import etree

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
from validieren import validieren  # noqa: E402

PAKET = os.path.dirname(HIER)
NS = {
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
    "qdt": "urn:un:unece:uncefact:data:standard:QualifiedDataType:100",
    "ubl": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}
FEHLT = {
    "de": r"\b(fehl\w*|weder|kein\w*|ohne(?! Umsatzsteuer)|nicht genau ein\w*)\b",
    "en": r"\b(missing|neither|no|none|without(?! VAT)|exactly once|does not (have|contain))\b",
}
# Ein leerer Wert ist auch kein zulässiger Code und kein Datum im richtigen Format.
LEER = {
    "de": FEHLT["de"] + r"|\b(leer\w*|ungültig\w*|nicht zulässig\w*|nicht das Format)\b",
    "en": FEHLT["en"] + r"|\b(empty|invalid|not permitted|not a valid|not have the format)\b",
}
# So heißen die Attribute in den Texten.
ATTRIBUTE = {
    "currencyID": {"de": "währung", "en": "currency"},
    "unitCode": {"de": "Einheit", "en": "unit"},
    "schemeID": {"de": "Schema", "en": "scheme"},
    "listID": {"de": "Schema", "en": "scheme"},
    "mimeCode": {"de": "MIME", "en": "MIME"},
    "format": {"de": "format=", "en": "format="},
}
# So heißen Elemente ohne Feldnummer in den Texten.
HILFSELEMENTE = {
    "TypeCode": {"de": "Steuerart|Dokumentart", "en": "tax type|document type"},
    "TaxScheme/ID": {"de": "Steuerart", "en": "tax type"},
    "ChargeIndicator": {"de": "ChargeIndicator", "en": "ChargeIndicator"},
    "Indicator": {"de": "ChargeIndicator", "en": "ChargeIndicator"},
    "ReferenceTypeCode": {"de": "Schema", "en": "scheme"},
    "ClassifiedTaxCategory/ID": {"de": "Umsatzsteuerkategorie", "en": "VAT category"},
    "LineExtensionAmount": {"de": "Unterposition", "en": "sub line"},
}
# Der Text stimmt auch ohne eines der Wörter oben.
AUSNAHMEN = {
    "BR-B-01": "Ein leerer Ländercode ist nicht IT, die Rechnung also keine reine Inlandsrechnung.",
    "BR-TMP-3": "Eine leere Einheit ist auch anders angegeben als die Einheit beim anderen Preis.",
}


def ort_von(e):
    return "/".join(etree.QName(x).localname for x in [e, *e.iterancestors()][::-1])


def varianten(felder):
    """{name: xml} mit name = <syntax>--<fassung>--<art>--<feld>, dazu die unveränderten Rechnungen."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    rechnungen = {}
    orte = {}
    for syntax in ("cii", "ubl"):
        for datei in sorted(glob.glob(os.path.join(PAKET, "testrechnungen", syntax, "fehlerfrei-*.xml"))):
            fassung = f"{syntax}--{os.path.basename(datei)[len('fehlerfrei-'):-4]}"
            baum = etree.parse(datei, parser)
            rechnungen[f"{fassung}--unverändert--"] = etree.tostring(baum, xml_declaration=True, encoding="UTF-8")
            for bt, feld in felder.items():
                if not feld[syntax] or not baum.xpath(feld[syntax], namespaces=NS):
                    continue
                for art in ("fehlt", "leer"):
                    kopie = copy.deepcopy(baum)
                    for x in kopie.xpath(feld[syntax], namespaces=NS):
                        if isinstance(x, str):
                            if art == "fehlt":
                                del x.getparent().attrib[x.attrname]
                            else:
                                x.getparent().set(x.attrname, "")
                        elif art == "fehlt":
                            x.getparent().remove(x)
                        elif not len(x):
                            x.text = ""
                    rechnungen[f"{fassung}--{art}--{bt}"] = etree.tostring(kopie, xml_declaration=True, encoding="UTF-8")
            mit_nummer = {x for f in felder.values() if f[syntax] for x in baum.xpath(f[syntax], namespaces=NS) if not isinstance(x, str)}
            hilfen = {}
            for stelle, e in enumerate(baum.iter("{*}*")):
                if not len(e) and e not in mit_nummer:
                    hilfen.setdefault(ort_von(e), set()).add(stelle)
            for ort, elemente in hilfen.items():
                nummer = orte.setdefault(ort, f"@{len(orte)}")
                for art in ("fehlt", "leer", "falsch"):
                    kopie = copy.deepcopy(baum)
                    for x in [x for stelle, x in enumerate(kopie.iter("{*}*")) if stelle in elemente]:
                        if art == "fehlt":
                            x.getparent().remove(x)
                        else:
                            x.text = "" if art == "leer" else "XYZ"
                    rechnungen[f"{fassung}--{art}--{nummer}"] = etree.tostring(kopie, xml_declaration=True, encoding="UTF-8")
            stellen = {}
            for e in baum.iter("{*}*"):
                for name in e.attrib:
                    stellen.setdefault(ort_von(e) + "/@" + name, []).append(e)
            for ort, elemente in stellen.items():
                name = ort.rsplit("@", 1)[1]
                nummer = orte.setdefault(ort, f"@{len(orte)}")
                werte = [e.get(name) for e in elemente]
                for art, neu in (("fehlt", None), ("leer", ""), ("falsch", "XYZ")):
                    for e in elemente:
                        if neu is None:
                            del e.attrib[name]
                        else:
                            e.set(name, neu)
                    rechnungen[f"{fassung}--{art}--{nummer}"] = etree.tostring(baum, xml_declaration=True, encoding="UTF-8")
                for e, wert in zip(elemente, werte):
                    e.set(name, wert)
    return rechnungen, {nummer: ort for ort, nummer in orte.items()}


def attribut_genannt(name, regel, sprache, felder):
    if re.search(ATTRIBUTE.get(name, {}).get(sprache, re.escape(name)), regel[sprache]["missing"], re.I):
        return True
    pfade = [felder[bt][s] or "" for bt in regel["fields"] for s in ("cii", "ubl")]
    return any(re.search(r"\[[^\]]*@" + name, p) or p.endswith("@" + name) for p in pfade)


def hilfselement_genannt(ort, regeln, sprache, felder):
    """Nennt einer der Texte das Element, oder steht es als Bedingung im Pfad eines Feldes?"""
    name = ort.rsplit("/", 1)[1]
    woerter = next((w[sprache] for ende, w in HILFSELEMENTE.items() if ort.endswith("/" + ende)), re.escape(name))
    for regel in regeln:
        if re.search(woerter, " ".join([regel[sprache]["missing"], *regel[sprache]["fix"]]), re.I):
            return True
        pfade = [felder[bt][s] or "" for bt in regel["fields"] for s in ("cii", "ubl")]
        if any(re.search(r"\[[^\]]*:" + name + r"\b", p) for p in pfade):
            return True
    return False


def main():
    arbeit = sys.argv[1]
    fassungen = (sys.argv[2] if len(sys.argv) > 2 else "cen", "xr")
    with open(os.path.join(PAKET, "daten", "fehlercodes.json"), encoding="utf-8") as f:
        daten = json.load(f)
    rechnungen, orte = varianten(daten["fields"])
    namen = list(rechnungen)
    print(len(namen), "Rechnungen", flush=True)
    gemeldet, abbruch = {}, 0
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(0, len(namen), 400):
            for name, ergebnis in validieren(arbeit, {n: rechnungen[n] for n in namen[i:i + 400]}, tmp, fassungen).items():
                gemeldet[name] = {code for codes in ergebnis.values() for code in codes or {}}
                abbruch += None in ergebnis.values()
    funde = {}
    geprueft = 0
    for name, codes in gemeldet.items():
        syntax, fassung, art, bt = name.split("--")
        codes = codes - gemeldet[f"{syntax}--{fassung}--unverändert--"]
        if bt in orte and "/@" not in orte[bt]:
            regeln = {c: daten["codes"][c] for c in codes if daten["codes"].get(c, {}).get("fields")}
            geprueft += len(regeln)
            for sprache in ("de", "en"):
                if regeln and "PEPPOL-EN16931-R008" not in codes and not hilfselement_genannt(orte[bt], regeln.values(), sprache, daten["fields"]):
                    funde.setdefault(("/".join(sorted(regeln)), sprache), set()).add(f"{orte[bt]} {art} ({syntax})")
            continue
        for code in codes:
            regel = daten["codes"].get(code)
            if not regel or regel["status"] == "technical" or code in AUSNAHMEN:
                continue
            ort = orte.get(bt)
            if not ort and bt not in regel["fields"]:
                continue
            geprueft += 1
            muster = {"fehlt": FEHLT, "leer": LEER, "falsch": {"de": "", "en": ""}}[art]
            for sprache in ("de", "en"):
                if not re.search(muster[sprache], regel[sprache]["missing"], re.I) or ort and not attribut_genannt(ort.rsplit("@", 1)[1], regel, sprache, daten["fields"]):
                    funde.setdefault((code, sprache), set()).add(f"{ort or bt} {art} ({syntax})")
    for (code, sprache), faelle in sorted(funde.items()):
        print(f"{code} ({sprache}): {', '.join(sorted(faelle))}. Text: {daten['codes'][code.split('/')[0]][sprache]['missing']}")
    print(f"Bei {abbruch} Rechnungen ist eine der beiden amtlichen Prüfungen abgestürzt, dort zählt nur die andere.")
    print(f"{geprueft} Meldungen zu fehlenden oder falschen Angaben geprüft, {len(funde)} Texte decken den Fall nicht ab")
    sys.exit(1 if funde or not geprueft else 0)  # nichts geprüft ist kein Erfolg


main()
