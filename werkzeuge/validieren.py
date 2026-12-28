#!/usr/bin/env python3
"""Prüft Rechnungen mit den amtlichen Regeln und legt die SVRL-Berichte ab.

Aufruf: python3 -I werkzeuge/validieren.py <arbeitsverzeichnis> <zielordner> <rechnung.xml|ordner>…
Das Arbeitsverzeichnis stammt von regeln_holen.sh. Je Rechnung entstehen
<zielordner>/cen/<name>.xml (EN 16931) und <zielordner>/xr/<name>.xml (XRechnung).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

SVRL = re.compile(r'<svrl:(?:failed-assert|successful-report)\b([^>]*)>')


def syntax(xml):
    """'cii', 'ubl' oder None, je nach Wurzelelement."""
    if b"urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100" in xml:
        return "cii"
    if b"urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" in xml or b"urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2" in xml:
        return "ubl"
    return None


def xsl(arbeit, fassung, syn):
    """Pfad der kompilierten Regeln: 'cen', 'xr' oder eine ältere CEN-Fassung wie '1.3.16'."""
    ordner = "xslt" if fassung in ("cen", "xr") else "alt"
    return os.path.join(arbeit, ordner, f"{fassung}-{syn}.xsl")


def validieren(arbeit, rechnungen, ziel, fassungen=("cen", "xr")):
    """rechnungen: {name: bytes}. Liefert {name: {fassung: {code: flag} oder None bei Abbruch}}."""
    ergebnis = {name: {} for name in rechnungen}
    klassen = [os.path.join(arbeit, "jars", j) for j in ("Saxon-HE-12.8.jar", "xmlresolver-5.2.2.jar", "xmlresolver-5.2.2-data.jar")]
    regeln = [xsl(arbeit, f, syn) for syn in sorted({syntax(x) for x in rechnungen.values()} - {None}) for f in fassungen]
    fehlt = [p for p in klassen + regeln if not os.path.isfile(p)]
    if fehlt:  # sonst sähe jede Prüfung wie ein Absturz aus
        sys.exit(f"Die amtlichen Regeln fehlen, zuerst regeln_holen.sh ausführen: {', '.join(fehlt)}")
    with tempfile.TemporaryDirectory() as tmp:
        for syn in ("cii", "ubl"):
            namen = {n: x for n, x in rechnungen.items() if syntax(x) == syn}
            if not namen:
                continue
            ein = os.path.join(tmp, syn)
            os.mkdir(ein)
            for n, x in namen.items():
                with open(os.path.join(ein, n + ".xml"), "wb") as f:
                    f.write(x)
            for fassung in fassungen:
                aus = os.path.join(ziel, fassung)
                os.makedirs(aus, exist_ok=True)
                for n in namen:
                    if os.path.exists(os.path.join(aus, n + ".xml")):
                        os.remove(os.path.join(aus, n + ".xml"))
                subprocess.run(["java", "-cp", ":".join(klassen), "net.sf.saxon.Transform", f"-s:{ein}", f"-xsl:{xsl(arbeit, fassung, syn)}", f"-o:{aus}"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                for n in namen:
                    bericht = os.path.join(aus, n + ".xml")
                    inhalt = ""
                    if os.path.exists(bericht):
                        with open(bericht, encoding="utf-8") as f:
                            inhalt = f.read()
                    # Nach einem Absturz fehlt der Bericht, ist leer oder hört mittendrin auf.
                    if not inhalt.rstrip().endswith("</svrl:schematron-output>"):
                        ergebnis[n][fassung] = None
                        continue
                    treffer = SVRL.findall(inhalt)
                    attribute = [dict(re.findall(r'(\w+)="([^"]*)"', t)) for t in treffer]
                    ergebnis[n][fassung] = {a.get("id", ""): a.get("flag", "") for a in attribute}
            shutil.rmtree(ein)
    return ergebnis


def sammeln(pfade):
    rechnungen = {}
    for p in pfade:
        dateien = [p] if os.path.isfile(p) else sorted(os.path.join(o, d) for o, _, ds in os.walk(p) for d in ds if d.endswith(".xml"))
        for d in dateien:
            with open(d, "rb") as f:
                xml = f.read()
            name = re.sub(r"\W+", "-", os.path.splitext(os.path.relpath(d, os.path.dirname(os.path.abspath(p))))[0]).strip("-")
            if syntax(xml):
                if name in rechnungen:
                    sys.exit(f"Zwei Rechnungen heißen {name}. Bitte statt der Dateien den gemeinsamen Ordner angeben.")
                rechnungen[name] = xml
    return rechnungen


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    alle = validieren(sys.argv[1], sammeln(sys.argv[3:]), sys.argv[2])
    for fassung in ("cen", "xr"):
        abbruch = [n for n, e in alle.items() if e.get(fassung) is None]
        sauber = sum(1 for e in alle.values() if e.get(fassung) == {})
        print(f"{fassung}: {len(alle)} Rechnungen, {sauber} ohne Meldung, {len(abbruch)} abgebrochen {abbruch[:5]}")
