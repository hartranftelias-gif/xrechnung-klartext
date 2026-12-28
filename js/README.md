# xrechnung-klartext für JavaScript

Version 0.1.0 · [English](README.en.md)

> **Testversion. Nicht von Fachleuten geprüft, keine Steuer- oder Rechtsberatung.**
>
> Stand der Regeln: EN 16931 (CEN) 1.3.17.1 vom 20.12.2026 (noch nicht amtlich veröffentlicht), XRechnung-Schematron (KoSIT) 2.6.0 vom 31.08.2026, Peppol BIS Billing 3.0.21 (nur die Regeln, die in der XRechnung stecken). Mit diesen Fassungen abgeglichen am 28.12.2026.

Übersetzt den Prüfbericht einer E-Rechnung in Klartext, auf Deutsch oder Englisch: Code, Stufe, was fehlt, wie man es behebt, betroffenes Feld.

Das Paket prüft selbst keine Rechnungen. Den Bericht erzeugt ein Prüfprogramm, zum Beispiel der KoSIT-Validator (Datei `…-report.xml`). Es geht auch jeder andere SVRL-Bericht oder einfacher Text. Liefert ein Prüfdienst den Bericht in JSON, ihn zuerst mit `JSON.parse` herauslesen, sonst fehlen Codes.

## Installieren

Bei npm gibt es das Paket noch nicht. Den Ordner `xrechnung-klartext` herunterladen, darin eine Paketdatei bauen und im eigenen Projekt installieren:

```sh
npm pack                                              # im Ordner xrechnung-klartext
npm install /pfad/zu/xrechnung-klartext-0.1.0.tgz     # im eigenen Projekt
```

Voraussetzung: Node.js 18 oder neuer. Keine weiteren Pakete. Im Browser geht es über ein Bündelprogramm wie Vite, webpack oder esbuild, die fertige Datei wird dabei etwa 500 KB größer (komprimiert 70 KB).

## Benutzen

```js
const fs = require('node:fs');
const { translate } = require('xrechnung-klartext');

const result = translate(fs.readFileSync('bericht.xml'));

for (const m of result.messages) {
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
- Läuft der Validator als Dienst (Version 1.x mit `-D`), steht der Bericht in der HTTP-Antwort. Hat die Rechnung Fehler, ist der Status 406. `fetch` liefert den Bericht trotzdem. `axios` braucht dafür `validateStatus: () => true`, sonst kommt statt des Berichts eine Ausnahme.
- Die Stufe im Ergebnis ist die, die auch über das Urteil des Validators entscheidet. Er stuft einige Regeln um, z. B. BR-CL-23 vom Fehler zur Warnung.
- Geprüft mit den Versionen 1.5.0 und 1.6.3 und der Vorschau 2.0.0-tp2. Das Berichtsformat von 2.0 ist noch ein Entwurf. Ändert es sich, muss das Paket vielleicht angepasst werden.

## Ist die Rechnung fehlerfrei?

Eine leere Liste genügt nicht. Erst `format` ansehen. Wer EN 16931 und XRechnung getrennt prüft, hat zwei Berichte: jeden einzeln übersetzen, nicht aneinanderhängen.

```js
const { translate } = require('xrechnung-klartext');

function summary(report) {
  const { format, messages } = translate(report);
  if (format !== 'svrl') return 'Der Bericht ist unvollständig oder nur Text. Es können Fehler fehlen.';
  const errors = messages.filter((m) => m.level === 'error').length;
  return errors === 0 ? 'Keine Fehler im Bericht.' : `${errors} verschiedene Fehler.`;
}

console.log(summary('Die Rechnung wurde geprüft.')); // Der Bericht ist unvollständig oder nur Text. …
```

## Ergebnis

`translate(report, options)` liefert `{ format, messages }`.

| `format` | Bedeutung |
|---|---|
| `svrl` | Bericht vollständig gelesen (SVRL oder KoSIT-Validator) |
| `svrl-incomplete` | Die Liste kann unvollständig sein: Der Bericht ist abgeschnitten oder beschädigt, die Prüfung ist abgebrochen, oder keine Regel hat gegriffen. Das passiert, wenn die Regeln nicht zur Rechnungsart passen, z. B. CII-Regeln für eine UBL-Rechnung, oder wenn der KoSIT-Validator die Kennung der Rechnung (BT-24) nicht kennt. |
| `text` | anderes Format: alle Codes gesammelt, die im Text vorkommen |

Jeder Code steht einmal in `messages`, in der Reihenfolge des Berichts und mit der höchsten gemeldeten Stufe:

| Feld | Inhalt |
|---|---|
| `code` | z. B. `BR-DE-15`; leer, wenn der Bericht keine brauchbare Kennung nennt |
| `status` | `verified` (Erklärung mit Testrechnung belegt), `unverified` (nur aus dem Regeltext abgeleitet), `technical` (Originaltext und allgemeiner Hinweis), `unknown` |
| `level`, `levelText` | `error`, `warning`, `info` oder `unknown`, dazu das Wort in der gewählten Sprache |
| `missing` | was fehlt oder nicht stimmt |
| `fix` | Liste der Schritte zum Beheben, leer bei unbekannten Codes |
| `fields` | betroffene Felder mit `id`, `name` und den XPaths `cii`, `ubl` (Rechnung) und `ublCreditNote` (Gutschrift). `null`: Das Feld gibt es in dieser Syntax nicht. |
| `original` | amtlicher Regeltext in der Sprache des Regelwerks (XRechnung deutsch, sonst englisch), `null` bei unbekannten Codes und bei `PEPPOL-…` (deren Originaltexte sind nicht enthalten) |

Die XPaths nutzen die üblichen Präfixe `rsm`, `ram`, `udt`, `qdt` (CII) sowie `ubl`, `cn`, `cac`, `cbc` (UBL). Kann ein Feld an zwei Stellen stehen, nennt der XPath beide, verbunden mit `|`. Bedingungen in eckigen Klammern gehören dazu: Fehlt z. B. `schemeID='VA'`, gilt die USt-IdNr. als nicht angegeben.

Falsche Aufrufe lösen einen Fehler aus: `TypeError`, wenn der Bericht weder String noch Bytes ist, `RangeError` bei einer anderen Sprache als `de` oder `en`.

## Sicherheit

- Der Bericht wird nur gelesen. Es gibt keinen XML-Parser und keine Entitäten, und nichts im Bericht kann einen Datei- oder Netzzugriff auslösen.
- Aus dem Bericht gelangt nur der Code in die Ausgabe, und der besteht nur aus Buchstaben, Ziffern, Punkt, Binde- und Unterstrich. Trotzdem in HTML wie jeden Text maskieren oder mit `textContent` setzen: Texte und XPaths enthalten Anführungszeichen.
- Der Aufwand wächst gleichmäßig mit der Größe des Berichts. Die Größe hochgeladener Dateien trotzdem begrenzen.

## Grenzen

Schema-Fehler werden nicht erklärt, im KoSIT-Bericht erscheinen sie als unbekannte Codes (`cvc-…`, ab Version 2.0 `schema-violation`). Bei Text zählt jeder Code, auch in einem Satz wie „BR-01 ist erfüllt“, und die Stufe ist die amtliche. Welche Regelfassungen geprüft sind, steht in `fehlercodes.json` unter `rulesets`. Die Texte sind keine Steuer- oder Rechtsberatung.

## Lizenzen

Eigener Code und eigene Texte: EUPL-1.2. Enthalten sind außerdem Texte von CEN (EUPL-1.2) und KoSIT (Apache-2.0). Bei jeder Weitergabe [LICENSE](../LICENSE), [LIZENZEN.md](../LIZENZEN.md) und den Ordner `lizenzen/` mitgeben.
