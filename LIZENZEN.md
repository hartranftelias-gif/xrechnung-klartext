# Lizenzen

[English version below](#licences-english)

## Eigener Teil: EUPL-1.2

Der eigene Programmcode und die eigenen Texte (Erklärungen, Anleitungen, Tests, Werkzeuge) stehen unter der European Union Public Licence, Version 1.2. Der vollständige Text steht in [LICENSE](LICENSE).

Copyright 2026 die Autoren von xrechnung-klartext  
Licensed under the EUPL-1.2

## Fremde Teile

Das Paket enthält Texte und Daten aus fremden Quellen. Für sie gelten die Lizenzen unten. Die vollständigen Lizenztexte liegen im Ordner `lizenzen/`.

| Inhalt | Quelle | Lizenz |
|---|---|---|
| Codes, Stufen und Originaltexte der EN-16931-Regeln (`BR-…`, `CII-…`, `UBL-…`) | CEN / Europäische Kommission, github.com/ConnectingEurope/eInvoicing-EN16931, Fassung 1.3.17.1 und ältere | EUPL-1.2 |
| Codes, Stufen und Originaltexte der XRechnung-Regeln (`BR-DE-…`, `BR-DEX-…`, `BR-TMP-…`) | KoSIT, github.com/itplr-kosit/xrechnung-schematron, 2.6.0 | Apache-2.0 |
| XML-Pfade der Felder (`cii`, `ubl`, `ublCreditNote`) | KoSIT, github.com/itplr-kosit/xrechnung-visualization, 03.12.2026 | Apache-2.0 |
| Testrechnungen (nur im Ordner `testrechnungen/`, nicht im npm-Paket) | KoSIT, `test/instances` in xrechnung-schematron | Apache-2.0 |
| Einzelne Meldungen und Sätze in Testberichten (nur im Ordner `tests/`, nicht im npm-Paket) | KoSIT, github.com/itplr-kosit/validator und github.com/itplr-kosit/validator-configuration-xrechnung, sowie Apache Xerces Java, Copyright The Apache Software Foundation, wie es im OpenJDK steckt | Apache-2.0 |

## Peppol-Regeln

Von den 23 Regeln `PEPPOL-EN16931-…` enthält das Paket nur die Kennung, die Stufe und eigene Erklärungen. Die Originaltexte sind nicht enthalten, denn OpenPEPPOL nennt für seine Regeldateien keine Lizenz (Stand 28.12.2026). `werkzeuge/regeln_holen.sh` lädt diese Dateien bei Bedarf direkt von OpenPEPPOL.

## Was an den übernommenen Daten geändert wurde (28.12.2026)

- Die Regeltexte sind unverändert. Wo eine Regel einen Wert aus der Rechnung einsetzt, steht „…“.
- Lauten die Texte für CII und UBL verschieden, stehen beide hintereinander, mit „CII:“ und „UBL:“ davor. Unterscheiden sie sich nur in Leer- und Satzzeichen oder Großschreibung, steht dort die CII-Fassung.
- Die Feldpfade sind zu vollständigen XPath-Ausdrücken zusammengesetzt.
- Die Testrechnungen sind gekürzt und je Datei um einen Fehler ergänzt.

Weder CEN noch KoSIT noch OpenPEPPOL haben dieses Paket geprüft oder empfohlen, und es ist kein Angebot dieser Stellen. Die Quellen übernehmen keine Gewähr für die Inhalte.

---

# Licences (English)

## Own part: EUPL-1.2

The package's own source code and its own texts (explanations, instructions, tests, tools) are licensed under the European Union Public Licence, version 1.2. The full text is in [LICENSE](LICENSE).

Copyright 2026 the authors of xrechnung-klartext (die Autoren von xrechnung-klartext)  
Licensed under the EUPL-1.2

## Third-party parts

The package contains texts and data from other sources. The licences below apply to them. The full licence texts are in the folder `lizenzen/`.

| Content | Source | Licence |
|---|---|---|
| Codes, levels and original texts of the EN 16931 rules (`BR-…`, `CII-…`, `UBL-…`) | CEN / European Commission, github.com/ConnectingEurope/eInvoicing-EN16931, version 1.3.17.1 and older | EUPL-1.2 |
| Codes, levels and original texts of the XRechnung rules (`BR-DE-…`, `BR-DEX-…`, `BR-TMP-…`) | KoSIT, github.com/itplr-kosit/xrechnung-schematron, 2.6.0 | Apache-2.0 |
| XML paths of the fields (`cii`, `ubl`, `ublCreditNote`) | KoSIT, github.com/itplr-kosit/xrechnung-visualization, 3 December 2026 | Apache-2.0 |
| Test invoices (only in the folder `testrechnungen/`, not in the npm package) | KoSIT, `test/instances` in xrechnung-schematron | Apache-2.0 |
| Individual messages and sentences in test reports (only in the folder `tests/`, not in the npm package) | KoSIT, github.com/itplr-kosit/validator and github.com/itplr-kosit/validator-configuration-xrechnung, and Apache Xerces Java, Copyright The Apache Software Foundation, as included in OpenJDK | Apache-2.0 |

## Peppol rules

Of the 23 rules `PEPPOL-EN16931-…`, the package contains only the identifier, the level and explanations of our own. The original texts are not included, because OpenPEPPOL does not state a licence for its rule files (as of 28 December 2026). If needed, `werkzeuge/regeln_holen.sh` downloads these files directly from OpenPEPPOL.

## Changes to the data taken over (28 December 2026)

- The rule texts are unchanged. Where a rule inserts a value from the invoice, the text shows “…”.
- If the texts for CII and UBL differ, both are given one after the other, preceded by “CII:” and “UBL:”. If they differ only in spaces, punctuation or upper and lower case, the CII version is used.
- The field paths are combined into complete XPath expressions.
- The test invoices are shortened, and one error is added per file.

Neither CEN nor KoSIT nor OpenPEPPOL has checked or recommended this package, and it is not offered by any of them. The sources give no warranty for the content.
