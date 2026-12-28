#!/usr/bin/env python3
"""Vergleicht jeden Feldpfad Knoten für Knoten mit der amtlichen KoSIT-Zuordnung.

Aufruf: python3 -I werkzeuge/pfade_vergleichen.py <arbeitsverzeichnis>
KoSIT ordnet mit xrechnung-visualization jedem Element einer Rechnung seine BT-
oder BG-Nummer zu. Dieses Programm lässt das für alle eigenen Testrechnungen,
dieselben Rechnungen als UBL-Gutschrift und alle amtlichen Beispiele rechnen.
Unsere Pfade müssen dieselben Elemente treffen. Ausnahmen stehen mit Grund in
AUSNAHMEN (Felder) und OHNE (Rechnungen). Endet mit Fehler, wenn sonst etwas
abweicht.
"""
import collections
import json
import os
import re
import subprocess
import sys
import tempfile

from lxml import etree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from felder_pruefen import NS, WURZEL  # noqa: E402
from gutschriften import PARSER, gutschrift  # noqa: E402

PAKET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XR = "{urn:ce.eu:en16931:2017:xoev-de:kosit:standard:xrechnung-1}"
XSL = {"cii": "cii-xr.xsl", "ubl": "ubl-invoice-xr.xsl", "ublCreditNote": "ubl-creditnote-xr.xsl"}
UBL = ("ubl", "ublCreditNote")

AUSNAHMEN = {
    **{(bt, s): "amtlich steht hier nur das Wurzelelement, die Prüfregeln meinen das Feld selbst" for bt in ("BT-23", "BT-24", "BG-16") for s in UBL},
    **{(bt, s): "amtlich zählt auch das Dokument mit Code 130 mit, das ist aber BT-18" for bt in ("BG-24", "BT-122") for s in UBL},
    **{("BT-21", s): "amtlich ohne Zuordnung, der Code steht in UBL am Anfang des Freitexts" for s in UBL},
    ("BG-19", "cii"): "amtlich steht hier der ganze Zahlungsteil, wir nennen die Mandatsreferenz",
    ("BT-9", "cii"): "amtlich endet der Pfad ein Element früher",
    ("BG-16", "cii"): "amtlich nur die erste von mehreren Zahlungsangaben",
    **{("BT-81", s): "wie BG-16 in CII" for s in XSL},
    ("BG-DEX-06", "ublCreditNote"): "amtlich fehlt das Element Item, laut UBL-Schema ist es nötig",
}
# Amtlich stehen hier feste Pfade: ohne Nummer der Position oder Steuergruppe und auch für Elemente, die fehlen.
OHNE_NUMMER = {(bt, "cii") for bt in ("BT-7", "BT-149", "BT-150")}
OHNE = {
    "BR-49": "ohne Zahlungsart ordnet KoSIT die Bankverbindung nicht zu, der Fehler ist absichtlich eingebaut",
    "PEPPOL-EN16931-R044": "der Preisnachlass ist absichtlich als Zuschlag gekennzeichnet",
    "issue116-xml": "amtliches Beispiel mit Leerzeichen vor VAT, KoSIT erkennt die Kategorie deshalb nicht",
}


def pfad(knoten):
    """Pfad ohne Namensräume wie im KoSIT-Stylesheet: Nummer nur bei gleichnamigen Geschwistern, Attribute mit @."""
    ende = ""
    if isinstance(knoten, str):
        ende = "/@" + knoten.attrname
        knoten = knoten.getparent()
    teile = []
    while knoten is not None:
        eltern = knoten.getparent()
        gleiche = [] if eltern is None else eltern.findall(knoten.tag)
        teile.append(etree.QName(knoten).localname + (f"[{gleiche.index(knoten) + 1}]" if len(gleiche) > 1 else ""))
        knoten = eltern
    return "/" + "/".join(reversed(teile)) + ende


def amtlich(quelle):
    """'/a:B/c:D[2]/@e | …' -> {'/B/D[2]/@e', …}"""
    return {re.sub(r"(?<=/)\w+:", "", p.strip()) for p in quelle.split(" | ")}


def eingaben(arbeit):
    """(Name, Baum) für alle Rechnungen, je nach Wurzel."""
    for syn in ("cii", "ubl"):
        ordner = os.path.join(PAKET, "testrechnungen", syn)
        for d in sorted(os.listdir(ordner)):
            yield f"{syn}-{d[:-4]}", etree.parse(os.path.join(ordner, d), PARSER)
            if syn == "ubl":
                yield f"gutschrift-{d[:-4]}", gutschrift(etree.parse(os.path.join(ordner, d), PARSER))
    for wurzel, _, dateien in sorted(os.walk(os.path.join(arbeit, "quellen"))):
        if "/instances" not in wurzel and "/examples" not in wurzel:
            continue
        for d in sorted(dateien):
            if d.endswith(".xml"):
                try:
                    yield "amtlich-" + re.sub(r"\W+", "-", os.path.relpath(os.path.join(wurzel, d), arbeit)), etree.parse(os.path.join(wurzel, d), PARSER)
                except etree.XMLSyntaxError:
                    pass


def main():
    arbeit = os.path.abspath(sys.argv[1])
    with open(os.path.join(PAKET, "daten", "felder.json"), encoding="utf-8") as f:
        felder = json.load(f)
    klassen = ":".join(os.path.join(arbeit, "jars", j) for j in ("Saxon-HE-12.8.jar", "xmlresolver-5.2.2.jar", "xmlresolver-5.2.2-data.jar"))
    baeume, gleich, abweichend = collections.defaultdict(dict), collections.Counter(), collections.defaultdict(list)
    for name, baum in eingaben(arbeit):
        art = WURZEL.get(etree.QName(baum.getroot()).localname)
        if art and not name.endswith(tuple(OHNE)):
            baeume[art][name] = baum
    with tempfile.TemporaryDirectory() as tmp:
        for art, rechnungen in baeume.items():
            ein, aus = os.path.join(tmp, art), os.path.join(tmp, art + "-aus")
            os.mkdir(ein)
            os.mkdir(aus)
            for name, baum in rechnungen.items():
                baum.write(os.path.join(ein, name + ".xml"), xml_declaration=True, encoding="UTF-8")
            subprocess.run(["java", "-cp", klassen, "net.sf.saxon.Transform", f"-s:{ein}", f"-o:{aus}",
                            "-xsl:" + os.path.join(arbeit, "quellen", "xrechnung-visualization", "src", "xsl", XSL[art])],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            for name, baum in rechnungen.items():
                datei = os.path.join(aus, name + ".xml")
                if not os.path.exists(datei):
                    continue
                soll = collections.defaultdict(set)
                for e in etree.parse(datei, PARSER).iter("{*}*"):
                    if e.get(XR + "id") and e.get(XR + "src") and "".join(e.itertext()).strip():
                        soll[e.get(XR + "id")] |= amtlich(e.get(XR + "src"))
                for bt, f in felder.items():
                    treffer = baum.xpath(f[art], namespaces=NS) if f[art] else []
                    # leere Elemente zählen auf beiden Seiten nicht
                    ist = {pfad(x) for x in treffer if isinstance(x, str) or "".join(x.itertext()).strip()}
                    # gleiche Nummern in Unterpositionen: unsere BT-Pfade meinen die Hauptposition
                    erwartet = soll[bt] if bt.startswith("BG-DEX") else {p for p in soll[bt] if "/SubInvoiceLine" not in p}
                    if (bt, art) in OHNE_NUMMER:
                        ist, erwartet = ({re.sub(r"\[\d+\]", "", p) for p in x} for x in (ist, erwartet))
                        erwartet = {p for p in erwartet if baum.xpath(re.sub(r"/(\w+)", r"/*[local-name()='\1']", p))}
                    if ist == erwartet:
                        gleich[bt, art] += bool(ist)
                    else:
                        abweichend[bt, art].append(f"{name}: wir {sorted(ist - erwartet)}, amtlich {sorted(erwartet - ist)}")
    print("Rechnungen:", {k: len(v) for k, v in baeume.items()}, "| bestätigte Pfade:", dict(collections.Counter(a for (_, a), n in gleich.items() if n)))
    fehler = {k: v for k, v in abweichend.items() if k not in AUSNAHMEN}
    for (bt, art), l in sorted(fehler.items()):
        print(f"ABWEICHUNG {bt} {art}, {len(l)} mal, z. B. {l[0]}")
    ohne = [(bt, a) for bt, f in felder.items() for a in XSL if f[a] and not gleich[bt, a] and (bt, a) not in AUSNAHMEN and (bt, a) not in fehler]
    unnoetig = [k for k in AUSNAHMEN if k not in abweichend]
    print("nie bestätigt:", ohne or "–", "| Ausnahmen, die nicht mehr nötig sind:", unnoetig or "–")
    if fehler or ohne or unnoetig:
        sys.exit(1)


if __name__ == "__main__":
    main()
