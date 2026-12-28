# Geprüfte Regelversionen

Stand der Prüfung: 28.12.2026. Alle Erklärungen und Testrechnungen beziehen sich auf diese Fassungen. Die Tabelle steht verkürzt auch in `fehlercodes.json` unter `rulesets`.

| Regelwerk | Fassung | Genauer Stand |
|---|---|---|
| EN 16931, Prüfregeln der CEN für CII und UBL | 1.3.17.1 vom 20.12.2026 | Commit `07682d7`. Die Dateien tragen schon diese Nummer, veröffentlicht war die Fassung am 28.12.2026 noch nicht (kein Versions-Tag). |
| XRechnung-Schematron der KoSIT | 2.6.0 vom 31.08.2026 | Commit `7e3ddbe`, Regeln identisch mit dem Tag `v2.6.0` |
| Peppol BIS Billing | 3.0.21 | so eingemischt wie im KoSIT-Build, Prüfsummen in `werkzeuge/regeln_holen.sh` |
| Feldzuordnung (XPath je BT/BG) | xrechnung-visualization vom 03.12.2026 | Commit `a144a93` |
| Entfallene Codes | CEN 1.3.12, 1.3.13, 1.3.14.2, 1.3.15, 1.3.16 | 30 Codes, die heute anders heißen oder gestrichen sind |

Quellen: `github.com/ConnectingEurope/eInvoicing-EN16931`, `github.com/itplr-kosit/xrechnung-schematron`, `github.com/itplr-kosit/xrechnung-visualization`, `github.com/OpenPEPPOL/peppol-bis-invoice-3`.

**Wichtig für die Praxis:** Die aktuelle KoSIT-Prüfkonfiguration (`v2026-08-31`) arbeitet noch mit CEN 1.3.16. Prüfberichte aus verschiedenen Programmen können deshalb für denselben Fehler verschiedene Codes nennen. Das Paket kennt beide.

## BR-CO-09: Ländercode der USt-IdNr.

Verglichen mit `werkzeuge/br_co_09.py`: gleiche Rechnung, verschiedene USt-IdNrn., geprüft mit sieben CEN-Fassungen.

| USt-IdNr. | 1.3.12 bis 1.3.16 | 1.3.17 (12.10.2026) | 1.3.17.1 (20.12.2026) |
|---|---|---|---|
| DE123456789 | ok | ok | ok |
| **EL**123456789 (Griechenland) | ok | **abgelehnt** | ok |
| GR123456789 | ok | ok | ok |
| SS123456789 (Südsudan) | CII abgelehnt, UBL ok | ok | ok |
| AN123456789 (Niederländische Antillen, aufgelöst) | CII ok, UBL abgelehnt | abgelehnt | abgelehnt |
| de123456789 (Kleinbuchstaben) | abgelehnt | abgelehnt | abgelehnt |
| 123456789 (ohne Ländercode) | abgelehnt | abgelehnt | abgelehnt |

Ergebnis: Mit 1.3.17 wurde die Länderliste erneuert, dabei fiel `EL` heraus. Der Regeltext erlaubt `EL` in allen Fassungen ausdrücklich („Nevertheless, Greece may use the prefix ‘EL’“). 1.3.17.1 nimmt `EL` wieder auf, sonst ändert diese Fassung keine Regel. Das Paket erklärt BR-CO-09 nach dem neuen Stand und weist auf den Fehler in 1.3.17 hin.

## Gleicher Code, andere Bedeutung

Seit 1.3.17 vergibt die CEN zwei Kürzel in CII und UBL genau umgekehrt. Jede Gruppe umfasst zehn Codes (-01 bis -10):

| Steuerkategorie | CII bis 1.3.16 | CII seit 1.3.17 | UBL bis 1.3.13 | UBL 1.3.14 bis 1.3.16 | UBL seit 1.3.17 |
|---|---|---|---|---|---|
| L (IGIC, Kanarische Inseln) | BR-AF | BR-IP | BR-IG | BR-AF | BR-IG |
| M (IPSI, Ceuta und Melilla) | BR-AG | BR-IG | BR-IP | BR-AG | BR-IP |

Ein Bericht nennt die Syntax nicht zuverlässig. Die Erklärungen zu BR-IG und BR-IP nennen deshalb beide Fälle.

Bei CII-SR-472 war der amtliche Text in 1.3.16 falsch: Er spricht von einem fehlenden Steuersatz. Geprüft wird in allen Fassungen dasselbe, nämlich dass das Element CategoryTradeTax höchstens einmal vorkommt. Das Paket nennt den berichtigten Text. Alle anderen Regeltexte, die sich seit CEN 1.3.12 und KoSIT 2.0.2 geändert haben, meinen noch dasselbe.

BR-51 (zu lange Kartennummer) ist in CII ein Fehler, in UBL nur eine Warnung. Es zählt die Stufe im Prüfbericht.

Die PEPPOL-Codes kommen auch in Berichten vor, die nur nach Peppol BIS Billing prüfen. Verglichen mit dem Original (3.0.21) bedeuten sie dort dasselbe, mit drei Unterschieden:

- PEPPOL-EN16931-R120 ist dort ein Fehler, bei der KoSIT eine Warnung.
- PEPPOL-EN16931-R043 heißt bei der KoSIT in CII R043-1 und R043-2.
- PEPPOL-EN16931-R053 meldet dort in CII auch einen fehlenden Steuerbetrag, bei der KoSIT nur einen mehrfachen.

## Der KoSIT-Validator stuft Regeln um

Die Konfiguration vom 31.08.2026 ändert je nach Rechnungsart die Stufe dieser Codes. Danach richtet sich das Urteil des Validators, und diese Stufe nennt auch das Paket:

- **zum Fehler:** CII-SR-452, -453, -454, -465, -466 und UBL-CR-646
- **zur Warnung:** BR-CL-21 und BR-CL-23
- **zur Information:** BR-CL-10, -11, -13, -21, -24, -25, -26, BR-CO-16, CII-SR-475, -476, UBL-CR-470 und UBL-CR-646

## Ältere KoSIT-Konfigurationen

Alle 654 Testrechnungen liefen auch durch die acht älteren Konfigurationen für XRechnung 3.0 (31.07.2023 bis 31.01.2026), mit angepasster Kennung außerdem durch zwei davor: 17.02.2023 (XRechnung 2.3) und 15.11.2021 (XRechnung 2.1). Dieselbe Testrechnung löst dort denselben Code aus, wenn sie die Schemaprüfung besteht. Ausnahmen, neben den Kürzeln oben:

| Code | steht in Berichten der Konfigurationen |
|---|---|
| BR-50, BR-TMP-4, -5 und -7 (CII), BR-TMP-6 (UBL) | erst vom 31.08.2026 |
| PEPPOL-EN16931-R120 (CII) | ab 31.01.2026 |
| BR-61 und BR-TMP-3 (CII), BR-DE-TMP-32 | ab 10.07.2025 |
| BR-DE-CVD-01 bis -06-b, BR-TMP-CVD-01 | ab 10.07.2025. Frühere kennen die Kennung für CVD nicht und prüfen solche Rechnungen gar nicht (`svrl-incomplete`). |
| BR-DEC-23 (CII), BR-TMP-2 | ab 21.03.2025 |
| BR-DEX-01 (CII) | ab 31.10.2024 |
| BR-DEX-13 bis -15, alle anderen PEPPOL-Codes | ab 31.07.2023 |
| BR-DEX-04 bis -12, BR-DE-27, -28, -30 und -31, BR-CL-26 (CII, vorher BR-CL-10) | ab 17.02.2023 |
| BR-66 und BR-67 (in CII nur BR-66 und erst ab 31.07.2023) | bis 10.07.2025 |
| BR-CO-25 | bis 31.01.2026 |

**Lücke in drei Konfigurationen von 2023** (31.07., 22.09. und 15.11.): Bei CII-Rechnungen fehlen 22 Codes für Zu- und Abschläge, nämlich BR-31 bis -33, BR-36 bis -38, BR-41 bis -44, BR-CO-21 bis -24, BR-DEC-01, -02, -05, -06, -24, -25, -27 und -28. Die damals neue Regel BR-66 stand davor und griff für dieselbe Stelle zuerst.

Auch Stufen haben sich geändert:

- **PEPPOL-EN16931-R120:** in UBL bis 10.07.2025 ein Fehler, heute eine Warnung.
- **Die anderen PEPPOL-Codes:** in CII bis 20.06.2024 nur Warnungen, heute Fehler.
- **BR-TMP-2:** bis 31.01.2026 eine Warnung, heute ein Fehler.
- **BR-51:** in UBL 2021 noch ein Fehler, heute eine Warnung.

Das Paket nennt immer die Stufe aus dem Prüfbericht.

## Regeln, die nie anschlagen

Bei diesen Regeln meldet die amtliche Prüfung nichts, obwohl der Fehler in der Testrechnung steckt. Die Gründe stehen je Code in `daten/nachweise.json`.

| Code | Syntax | Grund |
|---|---|---|
| BR-CO-05 bis BR-CO-08 | CII, UBL | Der Prüfausdruck ist immer erfüllt. Ob Grund und Grund-Code zusammenpassen, kann ein Programm nicht prüfen. |
| BR-CO-27 (bis 1.3.15) | CII | Eine allgemeinere Regel greift vorher für dieselbe Stelle. |
| BR-IG-08, BR-IP-08, BR-AF-08, BR-AG-08 | CII | Der Prüfausdruck sucht den Steuersatz an der falschen Stelle. |
| BR-IG-09, BR-IP-09, BR-AF-09, BR-AG-09 | CII | Der Prüfausdruck ist immer erfüllt. |
| BR-DEC-13, BR-DEC-15 | UBL | Der Prüfausdruck sucht die Währung an der falschen Stelle. Den Fehler meldet stattdessen UBL-DT-01. |

Die Codes BR-CO-05 bis -08 und BR-CO-27 können also in keinem Bericht stehen. Ihre Erklärungen sind nur aus dem Regeltext abgeleitet und als „ungeprüft“ markiert.

## Codes, die im KoSIT-Validator nicht erscheinen

Ausprobiert mit Validator 1.6.3 und der Konfiguration vom 31.08.2026, außerdem mit der Vorschau 2.0.0-tp2 und der Konfiguration, die die KoSIT dafür umgestellt hat (Stand 19.08.2026).

**BR-01 und BR-DE-21:** Der Validator wählt die Regeln nach der Kennung der Rechnung (BT-24) aus. Fehlt sie oder kennt er sie nicht, wendet er keine Regeln an, und das Paket meldet `svrl-incomplete` mit dem Grund `no-scenario-matched`. Steht dort nur `urn:cen.eu:en16931:2017`, gelten nur die Regeln der EN 16931.

**Regeln hinter der Schemaprüfung (nur Version 1.x):** Der Validator prüft zuerst das XML-Schema. Fehlt ein Element, das schon das Schema verlangt, meldet er nur den Schemafehler (`cvc-…`), und die Regel kommt nicht zum Zug:

- **Erscheinen dort nie:** in CII BR-26, in UBL BR-03, -15, -16, -24, -26, -31, -36, -41, -43, -46, -49 und -55.
- **Erscheinen dort nur, wenn das Element da, aber leer ist:** in CII BR-02 und BR-03, in UBL BR-02, BR-21 und BR-52.

Version 2.0 prüft nach einem Schemafehler weiter und nennt diese Codes neben `schema-violation`. Wer die Regeln ohne den Validator ausführt, bekommt sie ebenfalls.

## Aufbaufehler

Bevor ein Prüfprogramm die Regeln anwendet, prüft es, ob die Datei gültiges XML ist und zum XML-Schema passt. Die Codes `cvc-…` dafür kommen nicht von der KoSIT, sondern aus Java. Jede Erklärung ist mit absichtlich kaputten Rechnungen belegt: Der KoSIT-Validator 1.6.3 mit der Konfiguration vom 31.08.2026 meldet dort diesen Code und bei der unveränderten Rechnung keinen Aufbaufehler. Version 1.5.0 und die Vorschau 2.0.0-tp2 kommen zum selben Ergebnis.

| Code | Erklärung | CII | UBL |
|---|---|---|---|
| `cvc-complex-type.2.4.a` | Element unbekannt, falsch platziert oder doppelt, oder eines davor fehlt | belegt | belegt |
| `cvc-complex-type.2.4.b` | vorgeschriebenes Element fehlt | belegt | belegt |
| `cvc-complex-type.2.4.d` | Element zu viel | belegt | belegt |
| `cvc-datatype-valid.1.2.1` | falsches Datum, falsche Zahl, falsches Ja oder Nein | belegt | belegt |
| `cvc-complex-type.2.2` | Inhalt eines Elements ungültig | belegt | belegt |
| `cvc-type.3.1.2`, `cvc-type.3.1.3` | dasselbe | belegt | belegt, nur in Signaturen möglich |
| `cvc-enumeration-valid` | Wert nicht in der Liste | **ungeprüft**, das Schema enthält keine Werteliste | belegt, nur in Signaturen möglich |
| `cvc-pattern-valid` | Wert passt nicht zum Muster | **ungeprüft**, das Schema enthält kein Muster | belegt |
| `cvc-minLength-valid`, `cvc-maxLength-valid` | Wert zu kurz oder zu lang | belegt | **ungeprüft**, das Schema enthält keine Längengrenze |
| `cvc-attribute.3` | Wert eines Attributs ungültig | belegt | belegt |
| `cvc-complex-type.3.1` | Attribut hat nicht den vorgegebenen Wert | belegt | **ungeprüft**, das Schema gibt keinen Attributwert vor |
| `cvc-complex-type.3.2.2`, `cvc-elt.3.1` | Attribut nicht erlaubt | belegt | belegt |
| `cvc-type.3.1.1` | dasselbe | belegt | belegt, nur in Signaturen möglich |
| `cvc-complex-type.4` | vorgeschriebenes Attribut fehlt | **ungeprüft**, das Schema schreibt keines vor | belegt |
| alle übrigen `cvc-…` | allgemeiner Hinweis | belegt mit `cvc-complex-type.2.3` und `cvc-elt.4.2`, sonst **ungeprüft** | ebenso |
| `generic-error` (1.x), `not-wellformed` (2.0) | kein gültiges XML | belegt | belegt |
| ohne Code (1.x), `no-scenario-matched` (2.0) | keine passenden Regeln, z. B. falsche Kennung (BT-24) | belegt | belegt |

„Ungeprüft“ heißt bei den Codes mit eigener Erklärung: Dieser Fehler kann in dieser Syntax nach dem amtlichen Schema gar nicht vorkommen. Auch das rechnet `werkzeuge/aufbaufehler.py` nach. Die Ergebnisse stehen in `daten/nachweise-aufbau.json`.

## Codes, die das Paket nicht kennt

Diese Codes gibt das Paket als „unbekannt“ aus (verglichen mit allen veröffentlichten Fassungen von CEN und KoSIT seit 2017):

- **Nur in Peppol BIS Billing, nicht in der XRechnung:** 145 Codes der Fassung 3.0.21, z. B. DE-R-001, PEPPOL-EN16931-R003, PEPPOL-COMMON-R040 und die Regeln anderer Länder.
- **Nur für das Format EDIFACT**, das XRechnung und ZUGFeRD nicht nutzen: BR-34, BR-35, BR-39, BR-40, BR-CO-01, BR-CO-02, BR-G-11, BR-G-12.
- **Vor CEN 1.3.12 (April 2024) entfallen:** BR-58, BR-DEC-03, -04, -07, -08, CII-SR-029, UBL-CR-423, UBL-SR-38, UBL-SR-41.
- **Vor KoSIT-Schematron 2.0.2 (November 2023) entfallen:** BR-DE-13, BR-DE-18-a, BR-DE-29, BR-TMP-1, DE-R-1 bis DE-R-18.

## Ausblick: EN 16931:2026 und XRechnung 4.0

Eine neue Fassung der Norm und der XRechnung ist in Vorbereitung. Stand 28.12.2026, aus den Repos der KoSIT:

- Die Testsuite enthält schon erste Rechnungen mit der Kennung `urn:cen.eu:en16931:2026#compliant#urn:xeinkauf.de:kosit:xrechnung_4.0`. Im Bauskript steht dafür das Datum 31.07.2027 (`github.com/itplr-kosit/xrechnung-testsuite`, Commit `ccc5018`).
- Prüfregeln gibt es noch nicht: „CEN Schematron rules for EN16931:2026 are not available yet“ (`validator-configuration-xrechnung`, unfertiger Zweig vom 17.11.2026).

Dieses Paket gilt nur für EN 16931:2017 und XRechnung 3.0. Erscheinen die neuen Regeln, müssen alle Codes und Texte neu abgeglichen werden. Der KoSIT-Validator soll solche Rechnungen vorerst nur auf ihren XML-Aufbau prüfen. Ein Bericht ohne Meldungen heißt dann nicht, dass die Regeln erfüllt sind.

## Auf neue Fassungen umstellen

Am 28.12.2026 in einer Kopie durchgespielt, mit CEN 1.3.16 statt 1.3.17.1. `<regeln>` steht für einen neuen Ordner außerhalb des Repos.

1. Commits, Prüfsummen und Fassungen in `werkzeuge/regeln_holen.sh` und oben in `werkzeuge/regeln_lesen.py` eintragen. Dann `werkzeuge/regeln_holen.sh <regeln>` ausführen.
2. `python3 -I werkzeuge/regeln_lesen.py <regeln> daten/regeln.json` liest die Regeln neu ein. Es warnt, wenn die eingetragenen Fassungen nicht stimmen, und meldet Codes, die früher etwas anderes bedeuteten.
3. `python3 -I werkzeuge/bauen.py` bricht ab, wenn ein neuer Code noch keine Erklärung hat. Sie gehört in `daten/erklaerungen.json`, der Testfall dazu in `werkzeuge/testfaelle.py`.
4. `python3 -I werkzeuge/testrechnungen.py <regeln>` prüft alle Testrechnungen neu. Es meldet jede Regel, die entfallen ist oder sich anders verhält. Bei der Probe waren das CII-SR-475 und die 40 Codes BR-AF, BR-AG, BR-IG und BR-IP, die die CEN umbenannt hat.
5. `aussagen_pruefen.py`, `auswege_pruefen.py`, `amtliche_faelle.py`, `pfade_vergleichen.py` und `gutschriften.py`, jeweils mit `<regeln>` aufgerufen, melden Codes, Texte und Feldpfade, die nicht mehr stimmen.
6. `python3 -I werkzeuge/aufbaufehler.py <validator.jar> <scenarios.xml> <konfiguration>` prüft die Aufbaufehler mit dem KoSIT-Validator und seiner neuen Konfiguration.
7. Diese Datei und den Stand der Regeln oben in den sechs Anleitungen anpassen (`README.md` und `README.en.md`, auch in `js/` und `php/`). `bauen.py` erinnert daran.
