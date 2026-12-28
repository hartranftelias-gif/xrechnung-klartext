# xrechnung-klartext

Version 0.2.0 · [Changes](AENDERUNGEN.md) (German) · [Deutsch](README.md)

> **Test version. Not reviewed by experts, no tax or legal advice.**
> (Testversion. Nicht von Fachleuten geprüft, keine Steuer- oder Rechtsberatung.)
>
> Rule versions: EN 16931 (CEN) 1.3.17.1 of 20 December 2026 (not yet officially released), XRechnung Schematron (KoSIT) 2.6.0 of 31 August 2026, Peppol BIS Billing 3.0.21 (only the rules that are part of XRechnung). Compared with these versions on 28 December 2026.

Translates the validation report of an e-invoice into plain language. For developers of invoicing plugins, in two implementations with exactly the same result:

- [`js/`](js/README.en.md): JavaScript, Node.js 18 or later, no other packages, with TypeScript types
- [`php/`](php/README.en.md): PHP 7.4 or later, with Composer or simply copied, with an example for WordPress

**Input:** the validation report of an e-invoice, as SVRL XML, as the XML report of the KoSIT validator, or as text.
**Output:** a list in German or English. For each error: code, level, what is missing, how to fix it, and the affected field with its XML path for CII and UBL.

If the invoice fails before the rules are even applied, the package explains that, too: the file is not valid XML, its structure is wrong, or the validation program found no matching rules.

The package does not validate invoices itself. A validation program creates the report, for example the KoSIT validator. SVRL is the usual XML format for the result of such validation rules.

## Example

This message in the validation report:

```xml
<svrl:failed-assert id="BR-DE-15" flag="fatal" location="/*:Invoice[1]">
  <svrl:text>[BR-DE-15] Das Element "Buyer reference" (BT-10) muss übermittelt werden.</svrl:text>
</svrl:failed-assert>
```

becomes this entry (shown as JSON):

```json
{
  "code": "BR-DE-15",
  "status": "verified",
  "level": "error",
  "levelText": "Error",
  "missing": "The buyer reference is missing. For German public authorities, this is the Leitweg-ID.",
  "fix": [
    "For public authorities: ask the contracting authority for the Leitweg-ID and enter it.",
    "For companies: enter a reference that the buyer can assign, e.g. an order number, cost centre or customer number."
  ],
  "fields": [
    {
      "id": "BT-10",
      "name": "Buyer reference",
      "cii": "/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:BuyerReference",
      "ubl": "/ubl:Invoice/cbc:BuyerReference",
      "ublCreditNote": "/cn:CreditNote/cbc:BuyerReference"
    }
  ],
  "original": "[BR-DE-15] Das Element \"Buyer reference\" (BT-10) muss übermittelt werden."
}
```

If the structure of the file is wrong, the report of the KoSIT validator says, for example:

```xml
<rep:message code="cvc-complex-type.4" level="error">Attribute 'currencyID' must appear on element 'cbc:PayableAmount'.</rep:message>
```

This becomes:

```json
{
  "code": "cvc-complex-type.4",
  "status": "schema",
  "level": "error",
  "levelText": "Error",
  "missing": "A required attribute is missing. Affected: \"cbc:PayableAmount\" (attribute \"currencyID\").",
  "fix": [
    "Add the attribute. In UBL, for example, amounts need the currency (currencyID=\"EUR\") and attachments need the file type (mimeCode=\"application/pdf\").",
    "Usually the program that created the file is at fault. In that case, ask its provider or update the program.",
    "Then validate the file again: further errors may appear. Some validation programs check the remaining rules only once the structure is right."
  ],
  "fields": [],
  "original": "cvc-complex-type.4"
}
```

## Codes the package knows

1,683 codes from EN 16931 (CEN), XRechnung (KoSIT) and the Peppol rules that are part of XRechnung, plus structure errors:

| `status` | Number | Meaning |
|---|---|---|
| `verified` | 326 | Explained and proven: For each code there is a test invoice for which the official validation reports this code. For the same invoice without the error, it does not. |
| `unverified` | 5 | Explanation derived from the rule text only. These rules (BR-CO-05 to -08, BR-CO-27) never fire in the official validation. |
| `technical` | 1,352 | Technical rules `CII-…` and `UBL-…`: official original text and a general note, no explanation of our own. |
| `schema` | all `cvc-…` | Structure errors: The file is not valid XML, violates the XML schema, or the validation program found no matching rules. 17 codes `cvc-…` have an explanation of their own, all others get a general note. Proven with deliberately broken invoices and the KoSIT validator. What is unproven is listed in [REGELVERSIONEN.md](REGELVERSIONEN.md#aufbaufehler) (German, „ungeprüft“). |
| `unknown` | – | The code is not part of any rule set checked. Nothing is made up. |

The 23 codes `PEPPOL-…` have explanations of our own but no original text (`original` is `null`), because OpenPEPPOL does not state a licence for it. You find the original text in the validation report.

Versions checked and special cases: [REGELVERSIONEN.md](REGELVERSIONEN.md) (German).

## Limits

- **Structure errors hide other errors.** Many validation programs check the XML structure first and the remaining rules only once it is right. After fixing it, validate the file again: further errors may appear.
- **Names in structure errors** are only given if they appear in a German or English message from Java: at most ten places per error and only names made of ASCII characters, up to 100 characters. The package does not give the line and column, they are in the report of the KoSIT validator.
- **An empty list does not always mean “no errors”.** Only `format: "svrl"` means that a complete report was read, and even that only says something about the rules that were checked. If the report reveals why the list is empty, `reason` says so.
- **Old KoSIT configurations hide crashes.** Some invoices make the rule set crash, for example when an amount occurs twice. With the configuration of 31 August 2026, the report says so, and the package returns `svrl-incomplete`. With the configurations up to 31 January 2026, the report says “accept”, and only the validator itself shows the error in its output. The package cannot detect that. Therefore, use the latest configuration.
- **Text:** Every code counts, even in a sentence like “BR-01 is fulfilled”. Codes must be in upper case, as in the official reports. The level is then the official one, not the one from the report. The HTML report of the KoSIT validator also counts as text. It contains the whole invoice and the file name. If a code happens to appear there, it counts, too. On the screen, the validator cuts off long messages, so codes are missing there. If the file is not valid XML or no rules match, the package does not recognize this in the screen output or in the HTML report: `reason` then only says that no known code was found. It is better to use the XML report.
- **Pure Peppol invoices** without the XRechnung identifier have additional rules (`DE-R-…`, further `PEPPOL-…`). They appear as unknown.
- **Levels:** The level from the report counts. For the KoSIT validator, this is the one that also decides its verdict: It reclassifies some rules, e.g. BR-CL-23 from error to warning. In 8,224 reports of the validator (eleven configurations since 2021 and the preview 2.0), this was always true: If the result contains an error or `svrl-incomplete`, the validator rejected the invoice, otherwise it accepted it.
- The texts are no tax or legal advice.

## Folders

| Folder | Content |
|---|---|
| `js/`, `php/` | the two implementations with their instructions |
| `daten/` | common source: official rule texts, fields, explanations, evidence |
| `testrechnungen/` | test invoices in CII and UBL: one file per code with a deliberate error, plus versions without errors (`fehlerfrei-….xml`). Often several rules report the same error; `daten/nachweise.json` lists them. Invoices with structure errors are not stored here, `werkzeuge/aufbaufehler.py` builds them itself. |
| `tests/` | test cases that apply to both implementations |
| `werkzeuge/` | programs for building and checking |

Change texts only in `daten/`, then run `python3 -I werkzeuge/bauen.py`. The program copies the common file to JavaScript and PHP.

## Testing

Node.js and PHP with Composer are enough for the tests. The other tools need Python 3.9 or later with `lxml`, Java 11 or later, `git`, `curl` and `unzip`.

```sh
npm test                                             # tests for JavaScript
composer test                                        # tests for PHP
python3 -I werkzeuge/bauen.py --pruefen              # data complete and up to date?
werkzeuge/regeln_holen.sh /tmp/regeln                # download the official rules (once, needs Java)
python3 -I werkzeuge/testrechnungen.py /tmp/regeln   # build all test invoices and validate them officially
```

Three tests have time limits (“riesiger SVRL-Bericht”, “riesige bösartige Eingaben bleiben schnell”, “riesige bösartige Aufbaufehler bleiben schnell und richtig”). On a very busy computer, they can fail without an error in the code. In that case, repeat them on their own.

The other tools are described at the top of each file (in German). [REGELVERSIONEN.md](REGELVERSIONEN.md) explains how to switch to new rule versions (German).

## Licence

Our own code and texts: EUPL-1.2, see [LICENSE](LICENSE). The package also contains texts and data from CEN (EUPL-1.2) and KoSIT (Apache-2.0), see [LIZENZEN.md](LIZENZEN.md).
