<?php

/*
 * Tests ohne PHPUnit, damit sie überall laufen: php tests/run.php
 * Die Testfälle in ../../tests/faelle.json gelten auch für das JavaScript-Paket.
 * Ebenso die Fälle zu Aufbaufehlern in aufbau.json und aufbau-gross.json.
 */

declare(strict_types=1);

error_reporting(E_ALL);
set_error_handler(static function (int $no, string $msg, string $file, int $line): bool {
    throw new ErrorException($msg, 0, $no, $file, $line);
});
ini_set('memory_limit', '128M'); // üblicher Wert bei WordPress-Hostern

require __DIR__ . '/../src/Translator.php';

use XRechnungKlartext\Translator;

$count = 0;
$failed = 0;

function test(string $name, callable $run): void
{
    global $count, $failed;
    $count++;
    try {
        $run();
    } catch (Throwable $e) {
        $failed++;
        echo "FEHLER: $name\n    ", str_replace("\n", "\n    ", $e->getMessage()), ' (', basename($e->getFile()), ':', $e->getLine(), ")\n";
    }
}

/** @param mixed $actual @param mixed $expected */
function same($actual, $expected, string $what = ''): void
{
    if ($actual !== $expected) {
        $show = static function ($v): string {
            return substr(json_encode($v, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE), 0, 600);
        };
        throw new Exception("$what\nerwartet: " . $show($expected) . "\nbekommen: " . $show($actual));
    }
}

function ok(bool $condition, string $what): void
{
    if (!$condition) {
        throw new Exception($what);
    }
}

$cases = json_decode(file_get_contents(__DIR__ . '/../../tests/faelle.json'), true, 16, JSON_THROW_ON_ERROR);
foreach ($cases as $c) {
    test($c['name'], static function () use ($c): void {
        $result = Translator::translate($c['report'] ?? base64_decode($c['base64']));
        same($result['format'], $c['format'], 'format');
        same(array_map(static function (array $m): array {
            return [$m['code'], $m['level']];
        }, $result['messages']), $c['messages'], 'messages');
        foreach ($result['messages'] as $m) {
            same($m['original'] === null, $m['status'] === 'unknown' || strpos($m['code'], 'PEPPOL-') === 0, 'original');
            $out = json_encode([$m['code'], $m['missing'], $m['fix'], $m['fields']], JSON_THROW_ON_ERROR);
            ok(preg_match('/<|passwd|root:|lollol/', $out) === 0, "Inhalt des Berichts in der Ausgabe: $out");
        }
    });
}

test('vollständige Ausgabe einer erklärten Regel', static function (): void {
    $m = Translator::translate('BR-DE-15')['messages'][0];
    same(array_keys($m), ['code', 'status', 'level', 'levelText', 'missing', 'fix', 'fields', 'original']);
    same($m['levelText'], 'Fehler');
    ok(strpos($m['missing'], 'Käuferreferenz') !== false, 'missing');
    ok(count($m['fix']) >= 1, 'fix');
    same($m['fields'], [[
        'id' => 'BT-10',
        'name' => 'Käuferreferenz (bei Behörden: Leitweg-ID)',
        'cii' => '/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:BuyerReference',
        'ubl' => '/ubl:Invoice/cbc:BuyerReference',
        'ublCreditNote' => '/cn:CreditNote/cbc:BuyerReference',
    ]]);
    same($m['original'], '[BR-DE-15] Das Element "Buyer reference" (BT-10) muss übermittelt werden.');
});

test('technische Regel: Originaltext und allgemeiner Hinweis', static function (): void {
    $m = Translator::translate('CII-SR-001')['messages'][0];
    same($m['status'], 'technical');
    same($m['original'], '[CII-SR-001] - SpecifiedTransactionID should not be present');
    ok(strpos($m['missing'], 'Technische Regel') !== false, 'missing');
    ok(count($m['fix']) >= 1, 'fix');
    same($m['fields'], []);
});

test('unbekannter Code: nichts erfunden', static function (): void {
    $m = Translator::translate('BR-DE-99')['messages'][0];
    same([$m['code'], $m['status'], $m['level'], $m['levelText']], ['BR-DE-99', 'unknown', 'unknown', 'unbekannt']);
    ok(stripos($m['missing'], 'unbekannt') !== false, 'missing');
    same([$m['fix'], $m['fields'], $m['original']], [[], [], null]);
});

test('englische Ausgabe', static function (): void {
    $m = Translator::translate('BR-DE-15 CII-SR-001 BR-DE-99', 'en')['messages'];
    same(array_column($m, 'levelText'), ['Error', 'Warning', 'unknown']);
    ok(strpos($m[0]['missing'], 'The buyer reference is missing.') === 0, 'missing');
    ok(count($m[0]['fix']) >= 1, 'fix');
    same($m[0]['fields'][0]['name'], 'Buyer reference');
    ok(strpos($m[1]['missing'], 'Technical rule') === 0, 'technical');
    ok(strpos($m[2]['missing'], 'Unknown code') === 0, 'unknown');
    same($m[0]['original'], Translator::translate('BR-DE-15')['messages'][0]['original']);
    same(Translator::translate('BR-DE-15', 'de'), Translator::translate('BR-DE-15'));
});

test('unbekannte Sprache wird abgelehnt', static function (): void {
    foreach (['fr', 'de_DE', 'DE', '', '__proto__'] as $language) {
        try {
            Translator::translate('BR-01', $language);
        } catch (InvalidArgumentException $e) {
            ok(strpos($e->getMessage(), 'language') !== false, 'Meldung');
            continue;
        }
        throw new Exception("kein Fehler bei: $language");
    }
});

test('falscher Typ wird abgelehnt', static function (): void {
    foreach ([null, 1, [], ['BR-01']] as $x) {
        try {
            Translator::translate($x);
        } catch (TypeError $e) {
            continue;
        }
        throw new Exception('kein TypeError');
    }
});

test('zweites Laden stürzt nicht ab, z. B. wenn zwei Plugins das Paket mitbringen', static function (): void {
    require __DIR__ . '/../src/Translator.php';
    same(Translator::translate('BR-01')['messages'][0]['status'], 'verified');
});

test('jeder amtliche Code wird erkannt, als Text und als Kennung', static function (): void {
    $rules = json_decode(file_get_contents(__DIR__ . '/../../daten/regeln.json'), true, 16, JSON_THROW_ON_ERROR)['regeln'];
    $codes = array_keys($rules);
    ok(count($codes) > 1600, 'zu wenige Codes');
    $asText = Translator::translate(implode("\n", $codes))['messages'];
    $asSvrl = Translator::translate('<schematron-output>' . implode('', array_map(static function (string $c): string {
        return "<failed-assert id=\"$c\"/>";
    }, $codes)) . '</schematron-output>')['messages'];
    same(array_column($asText, 'code'), $codes);
    same($asSvrl, $asText);
    foreach ($asText as $m) {
        ok($m['status'] !== 'unknown', $m['code']);
        same($m['status'] === 'technical', preg_match('/^(CII|UBL)-/', $m['code']) === 1, $m['code']);
        // Von Peppol nur Kennung, Stufe und eigene Erklärung: Für die Originaltexte gibt es keine Lizenz.
        same([$m['original'] === null, $rules[$m['code']]['text'] === []], array_fill(0, 2, strpos($m['code'], 'PEPPOL-') === 0), $m['code']);
        foreach ($rules[$m['code']]['text'] as $text) {
            $plain = static function (string $t): string {
                return strtolower(preg_replace('/[^\p{L}\p{N}]/u', '', $t));
            };
            ok(strpos($plain($m['original']), $plain($text)) !== false, "{$m['code']}: Originaltext fehlt");
        }
    }
});

const SVRL = ['<svrl:schematron-output xmlns:svrl="http://purl.oclc.org/dsdl/svrl">', '</svrl:schematron-output>'];

test('riesiger SVRL-Bericht (200.000 Meldungen) mit 128 MB Speicher', static function (): void {
    $one = '<svrl:failed-assert id="BR-01" flag="fatal" location="/a[1]"><svrl:text>[BR-01]-x</svrl:text></svrl:failed-assert>' . "\n";
    $start = microtime(true);
    $r = Translator::translate(SVRL[0] . str_repeat($one, 200000) . str_replace('BR-01', 'BR-02', $one) . SVRL[1]);
    same(array_column($r['messages'], 'code'), ['BR-01', 'BR-02']);
    same($r['format'], 'svrl');
    ok(microtime(true) - $start < 10, 'zu langsam');
});

test('mehr als 1.000 Ebenen', static function (): void {
    $deep = static function (string $last): string {
        return SVRL[0] . '<svrl:failed-assert id="BR-01" flag="fatal"/>' . str_repeat('<a>', 1500) . str_repeat('</a>', 1499) . $last . SVRL[1];
    };
    same(Translator::translate($deep('</a>'))['format'], 'svrl');
    same(Translator::translate($deep('</b>'))['format'], 'svrl-incomplete');
});

test('riesige bösartige Eingaben bleiben schnell', static function (): void {
    $n = 5000000;
    $inputs = [
        'Leerzeichen' => [' ', $n],
        'Kleiner-Zeichen' => ['<', $n],
        'offenes Tag' => ['<a ', 1, 'b ', $n / 2],
        'ein langes Attribut' => [SVRL[0] . '<svrl:failed-assert id="', 1, 'a', $n, '" flag="fatal"/>' . SVRL[1], 1],
        'viele Nullen' => ['BR-', 1, '0', $n],
        'Nullen als Kennung' => [SVRL[0] . '<svrl:failed-assert id="B-', 1, '0', $n, '"/>' . SVRL[1], 1],
        'fast ein Code' => ['BR-DE-', $n / 6],
        'tief verschachtelt' => [SVRL[0], 1, '<a>', $n / 3],
        'Leerraum vor der Klammer' => [SVRL[0] . '<svrl:failed-assert>', 1, ' ', $n, '</svrl:failed-assert>' . SVRL[1], 1],
        'Doctype ohne Ende' => ['<!DOCTYPE a [', 1, '<!ENTITY a "b">', $n / 15],
        'Nullbytes' => ["\0", $n],
    ];
    foreach ($inputs as $name => $parts) {
        $input = '';
        for ($i = 0; $i < count($parts); $i += 2) {
            $input .= str_repeat($parts[$i], (int) $parts[$i + 1]);
        }
        $start = microtime(true);
        Translator::translate($input);
        $seconds = microtime(true) - $start;
        ok($seconds < 5, "$name: $seconds s");
    }
});

// Aufbaufehler: Die Rechnung scheitert schon vor den Geschäftsregeln. Je Meldung: Code, Status, Stufe,
// bei Status "schema" auch die verletzte Regel (original) und die im Text genannte Stelle.
$affected = static function (array $m, string $label): ?string {
    return preg_match("/ $label: (.+)\\.$/sD", $m['missing'], $found) === 1 ? $found[1] : null;
};
$short = static function (?array $m, string $label) use ($affected): ?array {
    return $m === null ? null : array_merge([$m['code'], $m['status'], $m['level']], $m['status'] === 'schema' ? [$m['original'], $affected($m, $label)] : []);
};
$quoted = static function (?string $text): array {
    preg_match_all('/[„"]([^„“"]+)[“"]/u', (string) $text, $found);
    return $found[1];
};
$structureCases = json_decode(file_get_contents(__DIR__ . '/../../tests/aufbau.json'), true, 16, JSON_THROW_ON_ERROR);
foreach ($structureCases as $c) {
    test("Aufbau: {$c['name']}", static function () use ($c, $affected, $short, $quoted): void {
        $de = Translator::translate($c['report']);
        $en = Translator::translate($c['report'], 'en');
        same($de['format'], $c['format'], 'format');
        same(array_map(static function (array $m) use ($short): array {
            return $short($m, 'Betroffen');
        }, $de['messages']), $c['messages'], 'messages');
        same($short($de['reason'], 'Betroffen'), $c['reason'], 'reason');
        same(array_keys($de), ['format', 'messages', 'reason']);
        // Englisch: dieselben Codes, Stufen und Namen
        $list = static function (array $result, string $label) use ($affected, $quoted): array {
            return array_map(static function (?array $m) use ($label, $affected, $quoted): ?array {
                return $m === null ? null : [$m['code'], $m['status'], $m['level'], $m['original'], count($m['fix']), $quoted($affected($m, $label))];
            }, array_merge($result['messages'], [$result['reason']]));
        };
        same($list($en, 'Affected'), $list($de, 'Betroffen'), 'englisch');
        foreach ([[$de, 'weitere Fehler'], [$en, 'further errors']] as [$result, $more]) {
            foreach (array_filter(array_merge($result['messages'], [$result['reason']])) as $m) {
                same(array_keys($m), ['code', 'status', 'level', 'levelText', 'missing', 'fix', 'fields', 'original']);
                $out = json_encode([$m['code'], $m['missing'], $m['fix'], $m['fields']], JSON_THROW_ON_ERROR);
                ok(preg_match('/[<>]|script/', $out) === 0, "Inhalt des Berichts in der Ausgabe: $out");
                if ($m['status'] === 'schema') {
                    ok(count($m['fix']) >= 2, $m['code']);
                    ok(strpos(end($m['fix']), $more) !== false, 'Hinweis auf weitere Fehler fehlt'); // Danach können weitere Fehler auftauchen
                }
            }
        }
    });
}

test('jeder erklärte Aufbaufehler hat eigene Texte in beiden Sprachen', static function (): void {
    ['codes' => $codes, 'reasons' => $reasons] = json_decode(file_get_contents(__DIR__ . '/../../daten/aufbaufehler.json'), true, 16, JSON_THROW_ON_ERROR);
    $own = array_values(array_filter(array_keys($codes), static function (string $code): bool {
        return strpos($code, 'cvc-') === 0;
    }));
    ok(count($own) >= 15, 'zu wenige Codes');
    $all = [];
    foreach (['de', 'en'] as $language) {
        $messages = Translator::translate(implode("\n", $own) . "\ncvc-neu.7", $language)['messages'];
        same(array_column($messages, 'code'), array_merge($own, ['cvc-neu.7']));
        same(array_unique(array_column($messages, 'status')), ['schema']);
        same(array_unique(array_column($messages, 'level')), ['error']);
        $general = array_pop($messages); // Codes ohne eigene Erklärung bekommen den allgemeinen Hinweis
        same($general['missing'], Translator::translate('schema-violation', $language)['messages'][0]['missing']);
        foreach ($messages as $m) {
            ok($m['missing'] !== $general['missing'], $m['code']);
        }
        $all[] = array_merge($messages, [$general], array_map(static function (string $name) use ($language): array {
            return Translator::translate($name === 'no-code-found' ? '' : '<r><noScenarioMatched></noScenarioMatched></r>', $language)['reason'];
        }, array_keys($reasons)));
    }
    [$de, $en] = $all;
    same(count($en), count($de));
    foreach ($de as $i => $m) {
        ok($en[$i]['missing'] !== $m['missing'], $m['code']);
        same(count($en[$i]['fix']), count($m['fix']), $m['code']);
        foreach ([$m, $en[$i]] as $x) {
            foreach (array_merge([$x['missing']], $x['fix']) as $t) {
                ok(preg_match('/^\S.*[.0-9]$/sD', $t) === 1, "{$m['code']}: $t");
            }
        }
        $english = preg_replace('/"[^"]*"/', '', implode(' ', array_merge([$en[$i]['missing']], $en[$i]['fix'])));
        ok(preg_match('/[äöüßÄÖÜ„“]|\b(der|die|das|und|oder|nicht|fehlt|angeben)\b/u', $english) === 0, "{$m['code']}: $english");
    }
});

test('riesige bösartige Aufbaufehler bleiben schnell und richtig', static function () use ($affected): void {
    foreach (json_decode(file_get_contents(__DIR__ . '/../../tests/aufbau-gross.json'), true, 16, JSON_THROW_ON_ERROR) as $c) {
        $input = '';
        foreach ($c['parts'] as [$part, $times]) {
            $input .= str_repeat($part, $times);
        }
        $start = microtime(true);
        $r = Translator::translate($input);
        ok(microtime(true) - $start < 5, "{$c['name']}: zu langsam");
        same([$r['format'], array_map(static function (array $m) use ($affected): array {
            return [$m['code'], $affected($m, 'Betroffen')];
        }, $r['messages'])], [$c['format'], $c['messages']], $c['name']);
    }
    $many = '';
    for ($i = 0; $i < 200000; $i++) {
        $many .= "cvc-complex-type.4: element 'a$i'\n";
    }
    same($affected(Translator::translate($many)['messages'][0], 'Betroffen'), '„a0“, „a1“, „a2“, „a3“, „a4“, „a5“, „a6“, „a7“, „a8“, „a9“ und weitere');
});

// Reicht das Speicherlimit von oben nicht, bricht PHP hier ab.
test('viele verschiedene erfundene Codes passen in den Speicher', static function (): void {
    $codes = [];
    for ($i = 0; $i < 170000; $i++) {
        $codes[] = 'cvc-' . chr(97 + $i % 26) . chr(97 + intdiv($i, 26) % 26) . chr(97 + intdiv($i, 676) % 26) . '.' . intdiv($i, 17576);
    }
    $text = implode(' ', $codes);
    unset($codes);
    same(count(Translator::translate($text)['messages']), 170000);
});

echo "$count Tests, $failed fehlgeschlagen (PHP ", PHP_VERSION, ")\n";
exit($failed === 0 ? 0 : 1);
