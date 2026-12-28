# xrechnung-klartext

Version 0.2.0 · [Änderungen](AENDERUNGEN.md) · [English](README.en.md)

> **Testversion. Nicht von Fachleuten geprüft, keine Steuer- oder Rechtsberatung.**
>
> Stand der Regeln: EN 16931 (CEN) 1.3.17.1 vom 20.12.2026 (noch nicht amtlich veröffentlicht), XRechnung-Schematron (KoSIT) 2.6.0 vom 31.08.2026, Peppol BIS Billing 3.0.21 (nur die Regeln, die in der XRechnung stecken). Mit diesen Fassungen abgeglichen am 28.12.2026.

Übersetzt den Prüfbericht einer E-Rechnung in Klartext. Für Entwickler von Rechnungs-Plugins, in zwei Fassungen mit exakt gleichem Ergebnis:

- [`js/`](js/README.md): JavaScript, Node.js ab 18, ohne weitere Pakete, mit TypeScript-Typen
- [`php/`](php/README.md): PHP ab 7.4, Composer oder einfach kopieren, mit Beispiel für WordPress

**Eingabe:** der Prüfbericht einer E-Rechnung, als SVRL-XML, als XML-Bericht des KoSIT-Validators oder als Text.
**Ausgabe:** eine Liste auf Deutsch oder Englisch. Je Fehler: Code, Stufe, was fehlt, wie man es behebt und das betroffene Feld mit XML-Pfad für CII und UBL.

Scheitert die Rechnung schon vor den Regeln, erklärt das Paket auch das: Die Datei ist kein gültiges XML, ihr Aufbau stimmt nicht, oder das Prüfprogramm hat keine passenden Regeln gefunden.

Das Paket prüft selbst keine Rechnungen. Den Bericht erzeugt ein Prüfprogramm, zum Beispiel der KoSIT-Validator. SVRL ist das übliche XML-Format für das Ergebnis solcher Prüfregeln.

## Beispiel

Aus dieser Meldung im Prüfbericht:

```xml
<svrl:failed-assert id="BR-DE-15" flag="fatal" location="/*:Invoice[1]">
  <svrl:text>[BR-DE-15] Das Element "Buyer reference" (BT-10) muss übermittelt werden.</svrl:text>
</svrl:failed-assert>
```

wird dieser Eintrag (hier als JSON):

```json
{
  "code": "BR-DE-15",
  "status": "verified",
  "level": "error",
  "levelText": "Fehler",
  "missing": "Die Käuferreferenz fehlt. Bei Behörden ist das die Leitweg-ID.",
  "fix": [
    "Bei Behörden: die Leitweg-ID beim Auftraggeber erfragen und eintragen.",
    "Bei Unternehmen: eine Angabe eintragen, die der Käufer zuordnen kann, z. B. Bestellnummer, Kostenstelle oder Kundennummer."
  ],
  "fields": [
    {
      "id": "BT-10",
      "name": "Käuferreferenz (bei Behörden: Leitweg-ID)",
      "cii": "/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:BuyerReference",
      "ubl": "/ubl:Invoice/cbc:BuyerReference",
      "ublCreditNote": "/cn:CreditNote/cbc:BuyerReference"
    }
  ],
  "original": "[BR-DE-15] Das Element \"Buyer reference\" (BT-10) muss übermittelt werden."
}
```

Stimmt der Aufbau der Datei nicht, steht im Bericht des KoSIT-Validators zum Beispiel:

```xml
<rep:message code="cvc-complex-type.4" level="error">Attribute 'currencyID' must appear on element 'cbc:PayableAmount'.</rep:message>
```

Daraus wird:

```json
{
  "code": "cvc-complex-type.4",
  "status": "schema",
  "level": "error",
  "levelText": "Fehler",
  "missing": "Ein vorgeschriebenes Attribut fehlt. Betroffen: „cbc:PayableAmount“ (Attribut „currencyID“).",
  "fix": [
    "Das Attribut ergänzen. In UBL brauchen z. B. Beträge die Währung (currencyID=\"EUR\") und Anhänge den Dateityp (mimeCode=\"application/pdf\").",
    "Meist ist das Programm schuld, das die Datei erzeugt hat. Dann den Anbieter fragen oder das Programm aktualisieren.",
    "Danach die Datei neu prüfen: Es können weitere Fehler auftauchen. Manche Prüfprogramme prüfen die übrigen Regeln erst, wenn der Aufbau stimmt."
  ],
  "fields": [],
  "original": "cvc-complex-type.4"
}
```

## Welche Codes das Paket kennt

1.683 Codes aus EN 16931 (CEN), XRechnung (KoSIT) und den Peppol-Regeln, die in der XRechnung stecken, dazu Aufbaufehler:

| `status` | Anzahl | Bedeutung |
|---|---|---|
| `verified` | 326 | Erklärung vorhanden und belegt: Zu jedem Code gibt es eine Testrechnung, bei der die amtliche Prüfung diesen Code meldet. Bei derselben Rechnung ohne den Fehler meldet sie ihn nicht. |
| `unverified` | 5 | Erklärung nur aus dem Regeltext abgeleitet. Diese Regeln (BR-CO-05 bis -08, BR-CO-27) schlagen in der amtlichen Prüfung nie an. |
| `technical` | 1.352 | Technische Regeln `CII-…` und `UBL-…`: amtlicher Originaltext und ein allgemeiner Hinweis, keine eigene Erklärung. |
| `schema` | alle `cvc-…` | Aufbaufehler: Die Datei ist kein gültiges XML, verstößt gegen das XML-Schema, oder das Prüfprogramm hat keine passenden Regeln gefunden. 17 Codes `cvc-…` haben eine eigene Erklärung, alle übrigen einen allgemeinen Hinweis. Belegt mit absichtlich kaputten Rechnungen am KoSIT-Validator. Was ungeprüft ist, steht in [REGELVERSIONEN.md](REGELVERSIONEN.md#aufbaufehler). |
| `unknown` | – | Der Code steht in keinem geprüften Regelwerk. Es wird nichts erfunden. |

Zu den 23 Codes `PEPPOL-…` gibt es eigene Erklärungen, aber keinen Originaltext (`original` ist `null`), denn OpenPEPPOL nennt dafür keine Lizenz. Der Originaltext steht im Prüfbericht.

Geprüfte Fassungen und Besonderheiten: [REGELVERSIONEN.md](REGELVERSIONEN.md).

## Grenzen

- **Aufbaufehler verdecken andere Fehler.** Viele Prüfprogramme prüfen zuerst den XML-Aufbau und die übrigen Regeln erst, wenn er stimmt. Nach dem Beheben die Datei neu prüfen: Es können weitere Fehler auftauchen.
- **Namen bei Aufbaufehlern** nennt das Paket nur, wenn sie in einer deutschen oder englischen Meldung von Java stehen: höchstens zehn Stellen je Fehler und nur Namen ohne Umlaute, bis 100 Zeichen. Zeile und Spalte nennt es nicht, sie stehen im Bericht des KoSIT-Validators.
- **Eine leere Liste heißt nicht immer „fehlerfrei“.** Nur bei `format: "svrl"` wurde ein vollständiger Bericht gelesen, und auch der sagt nur etwas über die Regeln, die geprüft wurden. Verrät der Bericht, warum die Liste leer ist, steht der Grund in `reason`.
- **Alte KoSIT-Konfigurationen verschweigen Abbrüche.** Manche Rechnungen lassen das Regelwerk abstürzen, z. B. wenn ein Betrag doppelt vorkommt. Mit der Konfiguration vom 31.08.2026 steht das im Bericht, und das Paket meldet `svrl-incomplete`. Mit den Konfigurationen bis 31.01.2026 steht im Bericht „annehmen“, und nur der Validator selbst zeigt den Fehler in seiner Ausgabe. Das kann das Paket nicht erkennen. Deshalb die neueste Konfiguration verwenden.
- **Text:** Jeder Code zählt, auch in einem Satz wie „BR-01 ist erfüllt“. Codes müssen großgeschrieben sein, wie in den amtlichen Berichten. Die Stufe ist dann die amtliche, nicht die aus dem Bericht. Der HTML-Bericht des KoSIT-Validators gilt auch als Text. Er enthält die ganze Rechnung und den Dateinamen. Steht dort zufällig ein Code, zählt er mit. Auf dem Bildschirm schneidet der Validator lange Meldungen ab, dort fehlen Codes. Ist die Datei kein gültiges XML oder passen keine Regeln, erkennt das Paket das weder dort noch im HTML-Bericht: Dann sagt `reason` nur, dass kein bekannter Code zu finden war. Besser den XML-Bericht verwenden.
- **Reine Peppol-Rechnungen** ohne XRechnung-Kennung haben zusätzliche Regeln (`DE-R-…`, weitere `PEPPOL-…`). Sie erscheinen als unbekannt.
- **Stufen:** Es zählt die Stufe aus dem Bericht. Beim KoSIT-Validator ist es die, die auch über sein Urteil entscheidet: Er stuft einige Regeln um, z. B. BR-CL-23 vom Fehler zur Warnung. In 8.224 Berichten des Validators (elf Konfigurationen seit 2021 und die Vorschau 2.0) galt immer: Steht im Ergebnis ein Fehler oder `svrl-incomplete`, hat der Validator die Rechnung abgelehnt, sonst angenommen.
- Die Texte sind keine Steuer- oder Rechtsberatung.

## Ordner

| Ordner | Inhalt |
|---|---|
| `js/`, `php/` | die beiden Fassungen mit ihren Anleitungen |
| `daten/` | gemeinsame Quelle: amtliche Regeltexte, Felder, Erklärungen, Nachweise |
| `testrechnungen/` | Testrechnungen in CII und UBL: je Code eine Datei mit einem absichtlichen Fehler, dazu fehlerfreie Fassungen (`fehlerfrei-….xml`). Einen Fehler melden oft mehrere Regeln, welche, steht in `daten/nachweise.json`. Rechnungen mit Aufbaufehlern liegen nicht hier, `werkzeuge/aufbaufehler.py` baut sie selbst. |
| `tests/` | Testfälle, die für beide Fassungen gelten |
| `werkzeuge/` | Programme zum Bauen und Prüfen |

Texte nur in `daten/` ändern, danach `python3 -I werkzeuge/bauen.py` ausführen. Das Programm kopiert die gemeinsame Datei zu JavaScript und PHP.

## Prüfen

Für die Tests genügen Node.js und PHP mit Composer. Die übrigen Werkzeuge brauchen Python ab 3.9 mit `lxml`, Java ab 11, `git`, `curl` und `unzip`.

```sh
npm test                                             # Tests JavaScript
composer test                                        # Tests PHP
python3 -I werkzeuge/bauen.py --pruefen              # Daten vollständig und aktuell?
werkzeuge/regeln_holen.sh /tmp/regeln                # amtliche Prüfregeln laden (einmalig, braucht Java)
python3 -I werkzeuge/testrechnungen.py /tmp/regeln   # alle Testrechnungen bauen und amtlich prüfen
```

Drei Tests haben Zeitgrenzen („riesiger SVRL-Bericht“, „riesige bösartige Eingaben bleiben schnell“, „riesige bösartige Aufbaufehler bleiben schnell und richtig“). Auf einem stark ausgelasteten Rechner können sie ohne Fehler im Code fehlschlagen. Dann allein wiederholen.

Weitere Werkzeuge, jeweils mit Beschreibung am Dateianfang: `validieren.py` (Rechnungen amtlich prüfen), `aufbaufehler.py` (belegt die Erklärungen zu Aufbaufehlern am KoSIT-Validator), `vergleichen.py` (JavaScript gegen PHP), `zufallseingaben.py` (verfremdete Berichte), `berichte_erfinden.py` (erfundene Berichte), `fehler_einbauen.py` (bemerken die Tests eingebaute Fehler?), `installation_pruefen.sh` (Anleitungen ausprobieren), `aussagen_pruefen.py` (stimmen die Texte auch, wenn eine Angabe fehlt?), `auswege_pruefen.py` (hilft jeder vorgeschlagene Weg wirklich?), `amtliche_faelle.py` (stimmt das Ergebnis mit den Prüffällen von CEN und KoSIT überein?), `felder_pruefen.py` und `pfade_vergleichen.py` (Feldpfade an Rechnungen und gegen die amtliche Zuordnung), `gutschriften.py` (alles noch einmal als UBL-Gutschrift), `regeln_lesen.py` und `br_co_09.py` (siehe [REGELVERSIONEN.md](REGELVERSIONEN.md)). Dort steht auch, wie man auf neue Regelfassungen umstellt.

## Lizenz

Eigener Code und eigene Texte: EUPL-1.2, siehe [LICENSE](LICENSE). Enthalten sind außerdem Texte und Daten von CEN (EUPL-1.2) und KoSIT (Apache-2.0), siehe [LIZENZEN.md](LIZENZEN.md).
