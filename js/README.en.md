# xrechnung-klartext for JavaScript

Version 0.1.0 · [Deutsch](README.md)

> **Test version. Not reviewed by experts, no tax or legal advice.**
> (Testversion. Nicht von Fachleuten geprüft, keine Steuer- oder Rechtsberatung.)
>
> Rule versions: EN 16931 (CEN) 1.3.17.1 of 20 December 2026 (not yet officially released), XRechnung Schematron (KoSIT) 2.6.0 of 31 August 2026, Peppol BIS Billing 3.0.21 (only the rules that are part of XRechnung). Compared with these versions on 28 December 2026.

Translates the validation report of an e-invoice into plain language, in German or English: code, level, what is missing, how to fix it, affected field.

The package does not validate invoices itself. A validation program creates the report, for example the KoSIT validator (file `…-report.xml`). Any other SVRL report or plain text works, too. If a validation service delivers the report inside JSON, extract it with `JSON.parse` first, otherwise codes will be missing.

## Installation

The package is not available on npm yet. Download the folder `xrechnung-klartext`, build a package file in it and install that file in your own project:

```sh
npm pack                                              # in the folder xrechnung-klartext
npm install /path/to/xrechnung-klartext-0.1.0.tgz     # in your own project
```

Requirement: Node.js 18 or later. No other packages. In the browser, use a bundler such as Vite, webpack or esbuild; the finished file grows by about 500 KB (70 KB compressed).

## Usage

```js
const fs = require('node:fs');
const { translate } = require('xrechnung-klartext');

const result = translate(fs.readFileSync('report.xml'), { language: 'en' });

for (const m of result.messages) {
  console.log(`${m.levelText} ${m.code}: ${m.missing}`);
  for (const step of m.fix) console.log(`  - ${step}`);
  for (const f of m.fields) console.log(`  Field ${f.id} ${f.name}: ${f.cii} | ${f.ubl}`);
}
```

It is best to pass files as bytes (`readFileSync` without `'utf8'`, in the browser `new Uint8Array(await file.arrayBuffer())`), then UTF-16 works, too. A string works as well.

German is the default:

```js
const { translate } = require('xrechnung-klartext');

const { messages } = translate('BR-DE-15');
console.log(messages[0].missing); // Die Käuferreferenz fehlt. Bei Behörden ist das die Leitweg-ID.
```

With ES modules: `import { translate } from 'xrechnung-klartext';`

## Report from the KoSIT validator

- Pass the XML file `…-report.xml`, not the output on the screen. Long messages are cut off there, and codes are missing.
- If the validator runs as a service (version 1.x with `-D`), the report is in the HTTP response. If the invoice has errors, the status is 406. `fetch` delivers the report anyway. `axios` needs `validateStatus: () => true`, otherwise it throws an exception instead of returning the report.
- The level in the result is the one that also decides the verdict of the validator. It reclassifies some rules, e.g. BR-CL-23 from error to warning.
- Tested with versions 1.5.0 and 1.6.3 and the preview 2.0.0-tp2. The report format of 2.0 is still a draft. If it changes, the package may have to be adapted.

## Is the invoice free of errors?

An empty list is not enough. Look at `format` first. If you validate EN 16931 and XRechnung separately, you have two reports: translate each one on its own, do not join them.

```js
const { translate } = require('xrechnung-klartext');

function summary(report) {
  const { format, messages } = translate(report, { language: 'en' });
  if (format !== 'svrl') return 'The report is incomplete or only text. Errors may be missing.';
  const errors = messages.filter((m) => m.level === 'error').length;
  return errors === 0 ? 'No errors in the report.' : `${errors} different errors.`;
}

console.log(summary('The invoice was checked.')); // The report is incomplete or only text. …
```

## Result

`translate(report, options)` returns `{ format, messages }`.

| `format` | Meaning |
|---|---|
| `svrl` | report read completely (SVRL or KoSIT validator) |
| `svrl-incomplete` | The list may be incomplete: The report is cut off or damaged, the validation was aborted, or no rule applied. This happens when the rules do not match the type of invoice, e.g. CII rules for a UBL invoice, or when the KoSIT validator does not know the identifier of the invoice (BT-24). |
| `text` | other format: all codes found in the text |

Each code appears once in `messages`, in the order of the report and with the highest level reported:

| Field | Content |
|---|---|
| `code` | e.g. `BR-DE-15`; empty if the report gives no usable identifier |
| `status` | `verified` (explanation proven with a test invoice), `unverified` (derived from the rule text only), `technical` (original text and general note), `unknown` |
| `level`, `levelText` | `error`, `warning`, `info` or `unknown`, plus the word in the chosen language |
| `missing` | what is missing or wrong |
| `fix` | list of steps to fix it, empty for unknown codes |
| `fields` | affected fields with `id`, `name` and the XPaths `cii`, `ubl` (invoice) and `ublCreditNote` (credit note). `null`: The field does not exist in this syntax. |
| `original` | official rule text in the language of the rule set (XRechnung German, otherwise English), `null` for unknown codes and for `PEPPOL-…` (their original texts are not included) |

The XPaths use the usual prefixes `rsm`, `ram`, `udt`, `qdt` (CII) and `ubl`, `cn`, `cac`, `cbc` (UBL). If a field can be in two places, the XPath names both, joined with `|`. Conditions in square brackets are part of the path: If, for example, `schemeID='VA'` is missing, the VAT ID counts as not stated.

Wrong calls throw an error: `TypeError` if the report is neither a string nor bytes, `RangeError` for a language other than `de` or `en`.

## Security

- The report is only read. There is no XML parser and there are no entities, and nothing in the report can trigger access to files or the network.
- Only the code gets from the report into the output, and it consists only of letters, digits, dots, hyphens and underscores. Still escape it in HTML like any other text or set it with `textContent`: Texts and XPaths contain quotation marks.
- The effort grows evenly with the size of the report. Still limit the size of uploaded files.

## Limits

Schema errors are not explained; in the KoSIT report they appear as unknown codes (`cvc-…`, from version 2.0 `schema-violation`). In text, every code counts, even in a sentence like “BR-01 is fulfilled”, and the level is the official one. The rule versions checked are listed in `fehlercodes.json` under `rulesets`. The texts are no tax or legal advice.

## Licences

Our own code and texts: EUPL-1.2. The package also contains texts from CEN (EUPL-1.2) and KoSIT (Apache-2.0). Whenever you pass it on, include [LICENSE](../LICENSE), [LIZENZEN.md](../LIZENZEN.md) and the folder `lizenzen/`.
