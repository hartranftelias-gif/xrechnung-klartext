# xrechnung-klartext for PHP

Version 0.1.0 · [Deutsch](README.md)

> **Test version. Not reviewed by experts, no tax or legal advice.**
> (Testversion. Nicht von Fachleuten geprüft, keine Steuer- oder Rechtsberatung.)
>
> Rule versions: EN 16931 (CEN) 1.3.17.1 of 20 December 2026 (not yet officially released), XRechnung Schematron (KoSIT) 2.6.0 of 31 August 2026, Peppol BIS Billing 3.0.21 (only the rules that are part of XRechnung). Compared with these versions on 28 December 2026.

Translates the validation report of an e-invoice into plain language, in German or English: code, level, what is missing, how to fix it, affected field.

The package does not validate invoices itself. A validation program creates the report, for example the KoSIT validator (file `…-report.xml`). Any other SVRL report or plain text works, too. If a validation service delivers the report inside JSON, extract it with `json_decode` first, otherwise codes will be missing.

## Installation

The package is not available on Packagist yet. Download the folder `xrechnung-klartext` and name it as the source in the `composer.json` of your own project:

```json
{
    "repositories": [
        { "type": "path", "url": "/path/to/xrechnung-klartext", "options": { "symlink": false } }
    ],
    "require": {
        "xrechnung-klartext/xrechnung-klartext": "^0.1"
    }
}
```

Then run `composer update`. Requirement: PHP 7.4 or later. No other packages. With PHP 7.4, the deprecated setting `mbstring.func_overload` must not be switched on (0 is usual), otherwise the result is wrong.

Without Composer: copy the folders `php/src` and `php/data` next to each other and include `src/Translator.php`.

## Usage

```php
<?php
require __DIR__ . '/vendor/autoload.php'; // without Composer: require '/path/to/src/Translator.php';

use XRechnungKlartext\Translator;

$result = Translator::translate(file_get_contents('report.xml'), 'en');

foreach ($result['messages'] as $m) {
    echo "{$m['levelText']} {$m['code']}: {$m['missing']}\n";
    foreach ($m['fix'] as $step) {
        echo "  - $step\n";
    }
    foreach ($m['fields'] as $f) {
        echo "  Field {$f['id']} {$f['name']}: {$f['cii']} | {$f['ubl']}\n";
    }
}
```

German is the default:

```php
<?php
require __DIR__ . '/vendor/autoload.php';

use XRechnungKlartext\Translator;

$messages = Translator::translate('BR-DE-15')['messages'];
echo $messages[0]['missing'], "\n"; // Die Käuferreferenz fehlt. Bei Behörden ist das die Leitweg-ID.
```

## Report from the KoSIT validator

- Pass the XML file `…-report.xml`, not the output on the screen. Long messages are cut off there, and codes are missing.
- If the validator runs as a service (version 1.x with `-D`), the report is in the HTTP response. If the invoice has errors, the status is 406. `wp_remote_post()` and cURL deliver the report anyway. Others need a setting: Guzzle `'http_errors' => false`, Symfony `getContent(false)`, `file_get_contents()` with `'ignore_errors' => true` in the stream context.
- The level in the result is the one that also decides the verdict of the validator. It reclassifies some rules, e.g. BR-CL-23 from error to warning.
- Tested with versions 1.5.0 and 1.6.3 and the preview 2.0.0-tp2. The report format of 2.0 is still a draft. If it changes, the package may have to be adapted.

## In WordPress

Copy the folders `php/src` and `php/data` into your own plugin, namely to `vendor/xrechnung-klartext/`, together with `LICENSE`, `LIZENZEN.md` and the folder `lizenzen`. The official plugin check of WordPress.org skips the folder `vendor` for third-party components. Anywhere else, it complains about missing protection against direct access. This example is a complete small plugin. It shows the validation report of an invoice under “Tools”:

```php
<?php
/**
 * Plugin Name: Example Invoice Check
 */
defined('ABSPATH') || exit;

require_once __DIR__ . '/vendor/xrechnung-klartext/src/Translator.php';

function example_report(string $report): string
{
    $language = strpos(get_user_locale(), 'de') === 0 ? 'de' : 'en';
    $result = \XRechnungKlartext\Translator::translate($report, $language);

    $html = '';
    if ($result['format'] !== 'svrl') {
        $html .= '<p>' . esc_html('The report is incomplete or only text. Errors may be missing.') . '</p>';
    } elseif ($result['messages'] === []) {
        $html .= '<p>' . esc_html('No messages in the report.') . '</p>';
    }
    foreach ($result['messages'] as $m) {
        $html .= '<h3>' . esc_html("{$m['levelText']} {$m['code']}") . '</h3><p>' . esc_html($m['missing']) . '</p><ul>';
        foreach ($m['fix'] as $step) {
            $html .= '<li>' . esc_html($step) . '</li>';
        }
        $html .= '</ul>';
    }
    return $html;
}

add_action('admin_menu', static function (): void {
    add_management_page('Validation report', 'Validation report', 'manage_options', 'example-report', static function (): void {
        // Load the report of your own validation program here.
        echo '<div class="wrap"><h1>Validation report</h1>', example_report(file_get_contents(__DIR__ . '/report.xml')), '</div>';
    });
});
```

If the report comes from a form field, apply `wp_unslash()` first: `Translator::translate(wp_unslash($_POST['report']))`. WordPress puts backslashes in front of all quotation marks there. Codes are then missing in the result or have the wrong level, and `format` is not `svrl`. Do not run the report through `sanitize_textarea_field()`, `wp_kses()` or `esc_html()` beforehand: That destroys the XML tags, and codes are missing or wrong. It is not necessary either, because the report is only read. Only the output is escaped, as in the example.

It does no harm if two plugins bring the package along: The version loaded first is used. If you want to be sure to use your own, replace the line `namespace XRechnungKlartext;` in your copy of `src/Translator.php` with your own namespace, e.g. `namespace MyPlugin\XRechnungKlartext;`, and then call `\MyPlugin\XRechnungKlartext\Translator`.

## Is the invoice free of errors?

An empty list is not enough. Look at `format` first. If you validate EN 16931 and XRechnung separately, you have two reports: translate each one on its own, do not join them.

```php
<?php
require __DIR__ . '/vendor/autoload.php';

use XRechnungKlartext\Translator;

function summary(string $report): string
{
    $result = Translator::translate($report, 'en');
    if ($result['format'] !== 'svrl') {
        return 'The report is incomplete or only text. Errors may be missing.';
    }
    $errors = count(array_filter($result['messages'], static function (array $m): bool {
        return $m['level'] === 'error';
    }));
    return $errors === 0 ? 'No errors in the report.' : "$errors different errors.";
}

echo summary('The invoice was checked.'), "\n"; // The report is incomplete or only text. …
```

## Result

`Translator::translate(string $report, string $language = 'de')` returns `['format' => …, 'messages' => […]]`.

`$report` is the report as text. Convert a `SimpleXMLElement` with `asXML()` first, a `DOMDocument` with `saveXML()`. Otherwise PHP silently takes only the white space from the `SimpleXMLElement`: The list stays empty, and `format` is `text`.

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

A language other than `de` or `en` throws an `InvalidArgumentException`.

## Security

- The report is only read. There is no XML parser and there are no entities, and nothing in the report can trigger access to files or the network.
- Only the code gets from the report into the output, and it consists only of letters, digits, dots, hyphens and underscores. Still escape every output with `esc_html()` or `htmlspecialchars()`: Texts and XPaths contain quotation marks.
- The effort grows evenly with the size of the report, and memory use stays small. Still limit the size of uploaded files.

## Limits

Schema errors are not explained; in the KoSIT report they appear as unknown codes (`cvc-…`, from version 2.0 `schema-violation`). In text, every code counts, even in a sentence like “BR-01 is fulfilled”, and the level is the official one. The rule versions checked are listed in `data/fehlercodes.json` under `rulesets`. The texts are no tax or legal advice.

## Licences

Our own code and texts: EUPL-1.2. The package also contains texts from CEN (EUPL-1.2) and KoSIT (Apache-2.0). Whenever you pass it on, include [LICENSE](../LICENSE), [LIZENZEN.md](../LIZENZEN.md) and the folder `lizenzen/`.
