#!/usr/bin/env python3
"""Vergleicht BR-CO-09 (Ländercode der USt-IdNr.) in mehreren CEN-Fassungen.

Aufruf: python3 -I werkzeuge/br_co_09.py <arbeitsverzeichnis von regeln_holen.sh>
Setzt verschiedene USt-IdNrn. in die fehlerfreie Testrechnung ein und lässt sie
mit jeder Fassung amtlich prüfen. 1.3.17.1 ist der Stand vom 20.12.2026.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validieren import validieren  # noqa: E402

RECHNUNGEN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "testrechnungen")
FASSUNGEN = {"1.3.12": "1.3.12", "1.3.13": "1.3.13", "1.3.14.2": "1.3.14.2", "1.3.15": "1.3.15", "1.3.16": "1.3.16", "1.3.17": "1.3.17", "cen": "1.3.17.1"}
NUMMERN = ["DE123456789", "EL123456789", "GR123456789", "SS123456789", "AN123456789", "de123456789", "123456789"]


def main():
    rechnungen = {}
    for syntax in ("cii", "ubl"):
        with open(os.path.join(RECHNUNGEN, syntax, "fehlerfrei-standard.xml"), "rb") as f:
            vorlage = f.read()
        assert vorlage.count(b">ATU123456789<") == 1
        for nummer in NUMMERN:
            rechnungen[f"{syntax}-{nummer}"] = vorlage.replace(b">ATU123456789<", f">{nummer}<".encode())
    with tempfile.TemporaryDirectory() as tmp:
        ergebnis = validieren(sys.argv[1], rechnungen, tmp, tuple(FASSUNGEN))
    print("| USt-IdNr. | Syntax | " + " | ".join(FASSUNGEN.values()) + " |")
    print("|---|---|" + "---|" * len(FASSUNGEN))
    for nummer in NUMMERN:
        for syntax in ("cii", "ubl"):
            zellen = []
            for fassung in FASSUNGEN:
                codes = ergebnis[f"{syntax}-{nummer}"][fassung]
                zellen.append("Abbruch" if codes is None else "abgelehnt" if "BR-CO-09" in codes else "ok")
            print(f"| {nummer} | {syntax.upper()} | " + " | ".join(zellen) + " |")


main()
