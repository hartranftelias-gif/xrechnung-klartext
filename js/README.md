# xrechnung-klartext für JavaScript

Version 0.2.0 · [Änderungen](../AENDERUNGEN.md) · [English](README.en.md)

> **Testversion. Nicht von Fachleuten geprüft, keine Steuer- oder Rechtsberatung.**
>
> Stand der Regeln: EN 16931 (CEN) 1.3.17.1 vom 20.12.2026 (noch nicht amtlich veröffentlicht), XRechnung-Schematron (KoSIT) 2.6.0 vom 31.08.2026, Peppol BIS Billing 3.0.21 (nur die Regeln, die in der XRechnung stecken). Mit diesen Fassungen abgeglichen am 28.12.2026.

Übersetzt den Prüfbericht einer E-Rechnung in Klartext, auf Deutsch oder Englisch: Code, Stufe, was fehlt, wie man es behebt, betroffenes Feld. Auch wenn die Rechnung schon am Aufbau der Datei scheitert, nennt es den Grund.

Das Paket prüft selbst keine Rechnungen. Den Bericht erzeugt ein Prüfprogramm, zum Beispiel der KoSIT-Validator (Datei `…-report.xml`). Es geht auch jeder andere SVRL-Bericht oder einfacher Text. Liefert ein Prüfdienst den Bericht in JSON, ihn zuerst mit `JSON.parse` herauslesen, sonst fehlen Codes.

## Installieren

Bei npm gibt es das Paket noch nicht. Den Ordner `xrechnung-klartext` herunterladen, darin eine Paketdatei bauen und im eigenen Projekt installieren:

```sh
npm pack                                              # im Ordner xrechnung-klartext
npm install /pfad/zu/xrechnung-klartext-0.2.0.tgz     # im eigenen Projekt
```

Voraussetzung: Node.js 18 oder neuer. Keine weiteren Pakete. Im Browser geht es über ein Bündelprogramm wie Vite, webpack oder esbuild, die fertige Datei wird dabei etwa 540 KB größer (komprimiert 75 KB).

## Benutzen

```js
const fs = require('node:fs');
const { translate } = require('xrechnung-klartext');

const { messages, reason } = translate(fs.readFileSync('bericht.xml'));

// reason: der Grund, wenn die Liste leer ist. Es hat dieselben Felder wie eine Meldung.
for (const m of reason ? [reason] : messages) {
  console.log(`${m.levelText} ${m.code}: ${m.missing}`);
  for (const step of m.fix) console.log(`  - ${step}`);
  for (const f of m.fields) console.log(`  Feld ${f.id} ${f.name}: ${f.cii} | ${f.ubl}`);
}
```

Dateien am besten als Bytes übergeben (`readFileSync` ohne `'utf8'`, im Browser `new Uint8Array(await datei.arrayBuffer())`), dann funktioniert auch UTF-16. Ein String geht ebenso.

Englisch:

```js
const { translate } = require('xrechnung-klartext');

const { messages } = translate('BR-DE-15', { language: 'en' });
console.log(messages[0].missing); // The buyer reference is missing. For German public authorities, this is the Leitweg-ID.
```

Mit ES-Modulen: `import { translate } from 'xrechnung-klartext';`

## Bericht vom KoSIT-Validator

- Die XML-Datei `…-report.xml` übergeben, nicht die Ausgabe auf dem Bildschirm. Dort sind lange Meldungen abgeschnitten, und Codes fehlen.
- Läuft der Validator als Dienst (Version 1.x mit `-D`), steht der Bericht in der HTTP-Antwort. Hat die Rechnung Fehler, ist der Status 406, bei ungültigem XML 422. `fetch` liefert den Bericht trotzdem. `axios` braucht dafür `validateStatus: () => true`, sonst kommt statt des Berichts eine Ausnahme.
- Stimmt der Aufbau der Rechnung nicht, prüft Version 1.x die übrigen Regeln gar nicht. Nach dem Beheben neu prüfen.
- Namen von Elementen kann das Paket nur nennen, wenn Java deutsche oder englische Meldungen schreibt. Sonst den Validator mit `java -Duser.language=en -jar …` starten.
- Die Stufe im Ergebnis ist die, die auch über das Urteil des Validators entscheidet. Er stuft einige Regeln um, z. B. BR-CL-23 vom Fehler zur Warnung.
- Geprüft mit den Versionen 1.5.0 und 1.6.3 und der Vorschau 2.0.0-tp2. Das Berichtsformat von 2.0 ist noch ein Entwurf. Ändert es sich, muss das Paket vielleicht angepasst werden.

## Ist die Rechnung fehlerfrei?

Eine leere Liste genügt nicht. Erst `reason` und `format` ansehen. Wer EN 16931 und XRechnung getrennt prüft, hat zwei Berichte: jeden einzeln übersetzen, nicht aneinanderhängen.

```js
const { translate } = require('xrechnung-klartext');

function summary(report) {
  const { format, messages, reason } = translate(report);
  if (reason) return reason.missing;
  if (format !== 'svrl') return 'Der Bericht ist unvollständig oder nur Text. Es können Fehler fehlen.';
  const errors = messages.filter((m) => m.level === 'error').length;
  return errors === 0 ? 'Keine Fehler im Bericht.' : `${errors} verschiedene Fehler.`;
}

console.log(summary('Die Rechnung wurde geprüft.')); // In diesem Text steht kein Fehlercode, den das Paket erkennt. …
```

## Ergebnis

`translate(report, options)` liefert `{ format, messages, reason }`.

| `format` | Bedeutung |
|---|---|
| `svrl` | Bericht vollständig gelesen (SVRL oder KoSIT-Validator) |
| `svrl-incomplete` | Die Liste kann unvollständig sein: Der Bericht ist abgeschnitten oder beschädigt, die Prüfung ist abgebrochen, oder keine Regel hat gegriffen. Das passiert, wenn die Regeln nicht zur Rechnungsart passen, z. B. CII-Regeln für eine UBL-Rechnung, oder wenn der KoSIT-Validator die Kennung der Rechnung (BT-24) nicht kennt. |
| `text` | anderes Format: alle Codes gesammelt, die im Text vorkommen |

Jeder Code steht einmal in `messages`, in der Reihenfolge des Berichts und mit der höchsten gemeldeten Stufe. Nur `schema-violation` vom KoSIT-Validator 2.0 kann mehrmals vorkommen, einmal je verletzter Regel:

| Feld | Inhalt |
|---|---|
| `code` | z. B. `BR-DE-15`; leer, wenn der Bericht keine brauchbare Kennung nennt |
| `status` | `verified` (Erklärung mit Testrechnung belegt), `unverified` (nur aus dem Regeltext abgeleitet), `technical` (Originaltext und allgemeiner Hinweis), `schema` (Aufbaufehler, siehe unten), `unknown` |
| `level`, `levelText` | `error`, `warning`, `info` oder `unknown`, dazu das Wort in der gewählten Sprache |
| `missing` | was fehlt oder nicht stimmt, bei Aufbaufehlern auch die betroffenen Elemente |
| `fix` | Liste der Schritte zum Beheben, leer bei unbekannten Codes |
| `fields` | betroffene Felder mit `id`, `name` und den XPaths `cii`, `ubl` (Rechnung) und `ublCreditNote` (Gutschrift). `null`: Das Feld gibt es in dieser Syntax nicht. |
| `original` | amtlicher Regeltext in der Sprache des Regelwerks (XRechnung deutsch, sonst englisch), bei Aufbaufehlern die verletzte Regel, `null` bei unbekannten Codes und bei `PEPPOL-…` (deren Originaltexte sind nicht enthalten) |

### Aufbaufehler

Bevor ein Prüfprogramm die Regeln anwendet, prüft es den Aufbau der Datei. Diese Fehler haben den `status` `schema`, und `original` nennt die verletzte Regel:

| `original` | Bedeutung |
|---|---|
| `cvc-…` | Verstoß gegen das XML-Schema, z. B. ein unbekanntes Element oder ein falsches Datum. Der Code stammt aus Java. Der KoSIT-Validator nennt ihn ab Version 2.0 nur noch im Text, `code` ist dann `schema-violation`. |
| `not-wellformed` | Die Datei ist kein gültiges XML. Beim KoSIT-Validator 1.x ist `code` dann `generic-error`. |
| `schema-violation` | Aufbaufehler ohne genauere Angabe |

Steht im Bericht, welches Element betroffen ist, nennt `missing` es am Ende, z. B. „Betroffen: „cbc:PayableAmount“ (Attribut „currencyID“).“ Nach dem Beheben die Datei neu prüfen: Es können weitere Fehler auftauchen.

### Warum ist die Liste leer?

`reason` ist `null` oder nennt den Grund, warum `messages` leer ist. Es hat dieselben Felder wie eine Meldung:

| `code` | `status` | Bedeutung |
|---|---|---|
| `no-scenario-matched` | `schema` | Der KoSIT-Validator hat keine passenden Regeln gefunden und nichts geprüft, z. B. weil die Spezifikationskennung (BT-24) fehlt oder falsch ist. |
| `no-code-found` | `unknown` | Im Text steht kein Code, den das Paket erkennt. Das heißt nicht, dass die Rechnung fehlerfrei ist. |

### Feldpfade und falsche Aufrufe

Die XPaths nutzen die üblichen Präfixe `rsm`, `ram`, `udt`, `qdt` (CII) sowie `ubl`, `cn`, `cac`, `cbc` (UBL). Kann ein Feld an zwei Stellen stehen, nennt der XPath beide, verbunden mit `|`. Bedingungen in eckigen Klammern gehören dazu: Fehlt z. B. `schemeID='VA'`, gilt die USt-IdNr. als nicht angegeben.

Falsche Aufrufe lösen einen Fehler aus: `TypeError`, wenn der Bericht weder String noch Bytes ist, `RangeError` bei einer anderen Sprache als `de` oder `en`.

## Sicherheit

- Der Bericht wird nur gelesen. Es gibt keinen XML-Parser und keine Entitäten, und nichts im Bericht kann einen Datei- oder Netzzugriff auslösen.
- Aus dem Bericht gelangen nur Codes in die Ausgabe und bei Aufbaufehlern die Namen der betroffenen Elemente und Attribute, höchstens zehn Stellen je Fehler. Codes und Namen bestehen nur aus Buchstaben von A bis Z, Ziffern, Punkt, Binde- und Unterstrich, Namen auch aus einem Doppelpunkt. Eine Rechnung kann falsche Codes und Namen in den Bericht schmuggeln, aber kein HTML. Trotzdem in HTML wie jeden Text maskieren oder mit `textContent` setzen: Texte und XPaths enthalten Anführungszeichen.
- Der Aufwand wächst gleichmäßig mit der Größe des Berichts. Die Größe hochgeladener Dateien trotzdem begrenzen.

## Grenzen

Aufbaufehler verdecken andere Fehler: Viele Prüfprogramme prüfen die übrigen Regeln erst, wenn der Aufbau stimmt. Eigene Erklärungen gibt es für 17 Codes `cvc-…`, alle übrigen bekommen einen allgemeinen Hinweis. Was daran ungeprüft ist, steht in [REGELVERSIONEN.md](../REGELVERSIONEN.md#aufbaufehler). Bei Text zählt jeder Code, auch in einem Satz wie „BR-01 ist erfüllt“, und die Stufe ist die amtliche. Welche Regelfassungen geprüft sind, steht in `fehlercodes.json` unter `rulesets`. Die Texte sind keine Steuer- oder Rechtsberatung.

## Lizenzen

Eigener Code und eigene Texte: EUPL-1.2. Enthalten sind außerdem Texte von CEN (EUPL-1.2) und KoSIT (Apache-2.0). Bei jeder Weitergabe [LICENSE](../LICENSE), [LIZENZEN.md](../LIZENZEN.md) und den Ordner `lizenzen/` mitgeben.
