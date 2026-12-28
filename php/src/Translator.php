<?php

declare(strict_types=1);

namespace XRechnungKlartext;

// Bringen zwei WordPress-Plugins das Paket mit, wird die Klasse nur einmal angelegt.
// Ein "return" an dieser Stelle genügt nicht, mit OPcache bricht PHP trotzdem ab.
if (!class_exists(Translator::class, false)) :

/**
 * Übersetzt Prüfberichte von E-Rechnungen (SVRL-XML, KoSIT-Bericht oder Text) in Klartext.
 * Gleicher Ablauf wie js/index.js: Änderungen immer in beiden Dateien.
 *
 * Der Bericht wird nur gelesen, nie ausgeführt: kein XML-Parser, keine Entitäten,
 * keine Netz- oder Dateizugriffe. Ausgewertet werden nur ASCII-Zeichen, deshalb
 * spielt die Zeichenkodierung des Berichts keine Rolle.
 *
 * xrechnung-klartext 0.2.0. Copyright 2026 die Autoren von xrechnung-klartext. Licensed under the EUPL-1.2, siehe LICENSE und LIZENZEN.md.
 */
final class Translator
{
    private const RANK = ['unknown' => 0, 'info' => 1, 'warning' => 2, 'error' => 3];
    private const FLAGS = [
        'fatal' => 'error',
        'error' => 'error',
        'warning' => 'warning',
        'information' => 'info',
        'info' => 'info',
    ];

    private const CODE = '(?:PEPPOL-[A-Z0-9]{1,12}-[A-Z]{1,3}\d{1,4}(?:-\d)?|BR(?:-[A-Z]{1,6}){0,2}-\d{1,3}(?:-[a-z])?|(?:CII|UBL)-[A-Z]{2}-\d{1,4}|[A-Z]{2}-R-\d{3}(?:-\d)?)';
    // Verstöße gegen das XML-Schema: Java nennt sie cvc-…, der KoSIT-Validator ab 2.0 schema-violation.
    private const SCHEMA_CODE = 'cvc-(?:(?:[A-Za-z]{1,30}-){1,3}valid|(?:[A-Za-z]{1,30}-){0,3}[A-Za-z]{1,30}(?=\.\d))(?:\.(?:\d{1,2}|[a-z])){0,9}|schema-violation';
    // Der KoSIT-Validator kürzt Meldungen auf dem Bildschirm mit "...|", auch mitten im Code. So ein Code zählt nicht.
    private const CODE_IN_TEXT = '/(?:^|[^A-Za-z0-9_])(?:(' . self::CODE . ')(?![A-Za-z0-9_]|-\d|(?:-[a-z]?)?\.{3}\|)'
        . '|(' . self::SCHEMA_CODE . ')(?![A-Za-z0-9_]|\.[A-Za-z0-9]|[.-]?\.{3}\|))/';
    private const CODE_AT_START = '/^[ \t\r\n]*\[(' . self::CODE . ')\]/';
    private const CODE_ONLY = '/^' . self::CODE . '$/D';
    private const VALID_ID = '/^[A-Za-z][A-Za-z0-9._-]{0,99}$/D';
    // Mit Java auf Französisch steht hinter dem Code ein Leerzeichen.
    private const SCHEMA_ID = '/^(cvc-[A-Za-z0-9._-]{1,96}) ?$/D';
    private const SCHEMA_AT_START = '/^[ \t\r\n]*+(cvc-[A-Za-z0-9._-]{1,96}) ?:/';
    // Farben im Terminal: Steuerzeichen, die auch mitten im Code stehen können.
    private const COLORS = '/\x1b\[[0-9;]*+[A-Za-z]/';
    // Zeilenumbruch in dieser Tabelle, ebenfalls mitten im Code: Spalte 1 geht weiter, die Spalten 2 bis 4 sind leer.
    // In Protokollen stehen davor noch ein Zeitstempel oder eigene Spalten (Docker Compose, loguru, NLog).
    private const TABLE_BREAK = '/\|\r?\n(?:[^|\r\n]*+\|){2,9} {7}\| {10}\| {10}\|/';

    private const NAME_END = " \t\r\n/>";
    private const QUOTE_OR_END = "\"'>";
    private const DECLARATION_MARK = "\"'[>";
    private const NAME = '/^(?:[\w.\-\x80-\xff]++:)?[\w.\-\x80-\xff]++$/D';
    // Von so vielen Ebenen merkt sich readReport die Namen der offenen Elemente. Echte Berichte haben keine 50.
    private const MAX_DEPTH = 1000;
    // Was in gültigem XML vor dem Wert eines Attributs und vor dem ">" stehen darf.
    private const BEFORE_VALUE = '/^[ \t\r\n]++[\w:.\-\x80-\xff]++[ \t\r\n]*+=[ \t\r\n]*+$/D';
    private const BEFORE_END = '/^[ \t\r\n]*+\/?$/D';
    private const SPACE_ONLY = '/^[ \t\r\n]*+$/D';
    private const ATTRIBUTES = ['id=', 'flag=', 'code=', 'level=', 'severity=', 'valid=', 'class=', 'name='];
    // CVR: Prüfschritte vor den Regeln und der Befund, der daraus zählt.
    private const EARLY_FINDINGS = ['parse-document' => 'not-wellformed', 'detect-scenarios' => 'no-scenario-matched'];

    // Meldung hinter einem cvc-Code: der Rest der Zeile oder im HTML-Bericht die übernächste Zelle.
    private const MESSAGE_IN_TEXT = '/^(?: ?: ([^\r\n]*+)|<\/td>[ \t\r\n]*+<td[^>]*+>[^<]*+<\/td>[ \t\r\n]*+<td[^>]*+>([^<]*+))/';
    // Namen in den deutschen und englischen Meldungen von Java. Der Bericht ist fremde Eingabe: Es zählen nur einfache Namen.
    // Nicht mit [Ee] beginnen: Ist pcre.jit aus, sucht PCRE sonst vor jedem Treffer den ganzen Rest nach der anderen Schreibweise ab.
    private const XML_NAME = '(?:[A-Za-z_][A-Za-z0-9_.-]{0,99}:)?[A-Za-z_][A-Za-z0-9_.-]{0,99}';
    private const ELEMENT = '/(?<=[Ee])lements? ([\'"])(?:\{"[^"]*+":)?(' . self::XML_NAME . ')\}?\1'
        . '(?:(?:\. One of | is not complete\. One of | gefunden\. | ist nicht vollst[^ -~]*+ndig\. )'
        . '[\'"]\{([ -&(-z|~]{1,20000}+)\}[\'"] (?:is expected|wird erwartet))?/';
    private const EXPECTED = '/^(?:"[^"]*+":)?(' . self::XML_NAME . ')$/D';
    private const ATTRIBUTE = '/(?<=[Aa])ttribut(?:e|s)?,? ([\'"])(?:http:\/\/www\.w3\.org\/2001\/XMLSchema-instance,)?(' . self::XML_NAME . ')\1/';
    private const ABOUT_ATTRIBUTE = '/^cvc-(?:attribute|complex-type\.[345]|type\.3\.1\.1|elt\.(?:3\.1|4\.1))/';
    // Ein falscher Wert steht als Paar im Bericht: erst, was am Wert nicht stimmt, direkt danach der Name des Elements.
    private const ABOUT_VALUE = '/^cvc-[A-Za-z]+-valid/';
    private const NAMES_VALUE = '/^cvc-(?:complex-type\.2\.2|type\.3\.1\.3|attribute\.3|elt\.4\.1)$/D';
    private const MAX_PLACES = 10;

    /** @var array<string, mixed>|null Inhalt von fehlercodes.json */
    private static $data = null;

    /**
     * Schreibweise ohne führende Nullen => amtlicher Code. Die CEN schreibt z. B. im
     * Regeltext CII-SR-004, die Kennung derselben Regel ist aber CII-SR-04.
     *
     * @var array<string, string>
     */
    private static $spellings = [];

    /**
     * @param string $report Prüfbericht als SVRL-XML, KoSIT-Bericht oder Text
     * @param string $language Sprache der Ausgabe: 'de' oder 'en'
     * @return array{format: string, messages: list<array<string, mixed>>, reason: array<string, mixed>|null}
     */
    public static function translate(string $report, string $language = 'de'): array
    {
        self::load();
        if (!isset(self::$data['levels'][$language])) {
            throw new \InvalidArgumentException('language muss "de" oder "en" sein');
        }
        // UTF-16 enthält bei ASCII-Zeichen Nullbytes. Ohne sie bleibt lesbares ASCII übrig.
        // Mehr als fünf hintereinander gibt es in keiner Kodierung: Dort fehlt ein Stück der Datei.
        $hasGap = strpos(rtrim($report, "\0"), "\0\0\0\0\0\0") !== false;
        $text = str_replace("\0", '', $report);

        // Ein Eintrag je Code, bei Aufbaufehlern je verletzter Regel, in der Reihenfolge des Berichts. Es gilt die höchste Stufe.
        $entries = [];
        $valueError = ''; // Aufbaufehler, dessen Element erst die nächste Meldung nennt
        $add = static function (string $code, string $rule, string $level, string $text, bool $isNext) use (&$entries, &$valueError, $language): void {
            $key = "$code $rule";
            if (!isset($entries[$key])) {
                $entries[$key] = ['code' => $code, 'rule' => $rule, 'level' => $level, 'places' => []];
            }
            if (self::RANK[$level] > self::RANK[$entries[$key]['level']]) {
                $entries[$key]['level'] = $level;
            }
            $isValue = preg_match(self::ABOUT_VALUE, $rule) === 1;
            $place = strpos($rule, 'cvc-') === 0 && !$isValue ? self::placeOf($rule, $text, self::$data['places'][$language]) : '';
            foreach ([$key, $isNext && preg_match(self::NAMES_VALUE, $rule) === 1 ? $valueError : ''] as $k) {
                if ($k !== '' && $place !== '' && count($entries[$k]['places']) <= self::MAX_PLACES) {
                    $entries[$k]['places'][$place] = $place;
                }
            }
            $valueError = $isValue ? $key : '';
        };

        $reason = ''; // Warum es keine Meldungen gibt
        $format = self::readReport($text, static function (array $found) use ($add, &$reason): void {
            if ($found['isReason']) {
                $reason = $found['id'];
                return;
            }
            $code = self::codeOf($found);
            $rule = self::ruleOf($code, $found);
            $add($code, $rule, self::FLAGS[$found['flag']] ?? self::officialLevel($rule), $found['text'], true);
        });
        if ($hasGap && $format === 'svrl') {
            $format = 'svrl-incomplete';
        }
        if ($format === 'text') {
            $reason = 'no-code-found';
            $text = (string) preg_replace([self::COLORS, self::TABLE_BREAK], '', $text);
            $isNext = false; // Der KoSIT-Validator trennt die Meldungen einer Rechnung auf dem Bildschirm mit ";".
            $next = self::codeInText($text, 0);
            while ($next !== null) {
                ['code' => $code, 'isSchema' => $isSchema, 'end' => $end] = $next;
                $next = self::codeInText($text, $end);
                $rest = $isSchema ? (string) substr($text, $end, ($next === null ? strlen($text) : $next['start']) - $end) : '';
                preg_match(self::MESSAGE_IN_TEXT, $rest, $m);
                $add($code, $code, self::officialLevel($code), $m[2] ?? $m[1] ?? '', $isNext);
                $isNext = substr($rest, -1) === ';';
            }
        }
        // Jeder Eintrag wird sofort durch seine Meldung ersetzt, sonst läge bei vielen Codes alles doppelt im Speicher.
        foreach ($entries as &$entry) {
            $entry = self::message($entry, self::explanation($entry['rule']), $language);
        }
        unset($entry);
        $messages = array_values($entries);
        $why = $messages === [] && $reason !== '' ? self::$data['reasons'][$reason] : null;
        return [
            'format' => $format,
            'messages' => $messages,
            'reason' => $why === null ? null : self::message(['code' => $reason, 'rule' => $reason, 'level' => $why['level'], 'places' => []], $why, $language),
        ];
    }

    private static function load(): void
    {
        if (self::$data !== null) {
            return;
        }
        $json = (string) file_get_contents(dirname(__DIR__) . '/data/fehlercodes.json');
        self::$data = json_decode($json, true, 16, JSON_THROW_ON_ERROR);
        foreach (array_keys(self::$data['codes']) as $code) {
            self::$spellings += [self::withoutZeros($code) => $code];
        }
    }

    private static function withoutZeros(string $code): string
    {
        return (string) preg_replace('/([^0-9])0+(?=[0-9])/', '$1', $code);
    }

    /** Amtliche Schreibweise des Codes oder der Code unverändert. */
    private static function normalize(string $code): string
    {
        // Genauer Treffer zuerst: CII-DT-010 und CII-DT-0010 sind verschiedene Regeln.
        return isset(self::$data['codes'][$code]) ? $code : (self::$spellings[self::withoutZeros($code)] ?? $code);
    }

    /**
     * Erklärung einer Regel oder null. Für die übrigen cvc-Codes gilt die allgemeine.
     *
     * @return array<string, mixed>|null
     */
    private static function explanation(string $rule): ?array
    {
        return self::$data['codes'][$rule] ?? (strpos($rule, 'cvc-') === 0 ? self::$data['codes']['schema-violation'] : null);
    }

    private static function officialLevel(string $rule): string
    {
        return self::explanation($rule)['level'] ?? 'unknown';
    }

    /**
     * Nächster Code im Text ab der Position $from oder null.
     *
     * @return array{code: string, isSchema: bool, start: int, end: int}|null
     */
    private static function codeInText(string $text, int $from): ?array
    {
        if (preg_match(self::CODE_IN_TEXT, $text, $m, PREG_OFFSET_CAPTURE, $from) !== 1) {
            return null;
        }
        $isSchema = isset($m[2]);
        [$code, $start] = $isSchema ? $m[2] : $m[1];
        return ['code' => $isSchema ? $code : self::normalize($code), 'isSchema' => $isSchema, 'start' => $start, 'end' => $start + strlen($code)];
    }

    /**
     * Code einer Meldung. Manche Regelwerke vergeben eigene Kennungen und
     * nennen den amtlichen Code nur am Anfang des Textes: "[BR-02]-An Invoice …".
     *
     * @param array{id: string, flag: string, text: string} $found
     */
    private static function codeOf(array $found): string
    {
        if (preg_match(self::SCHEMA_ID, $found['id'], $m) === 1) {
            return $m[1];
        }
        $code = preg_match(self::VALID_ID, $found['id']) === 1 ? self::normalize($found['id']) : '';
        if (preg_match(self::CODE_ONLY, $code) === 1) {
            return $code;
        }
        return preg_match(self::CODE_AT_START, $found['text'], $m) === 1 ? self::normalize($m[1]) : $code;
    }

    /**
     * Verletzte Regel. Manche Codes sagen nur "Aufbaufehler", die Regel steht dann im Text oder im Prüfschritt.
     *
     * @param array{text: string, step: string} $found
     */
    private static function ruleOf(string $code, array $found): string
    {
        if ($code === 'schema-violation') {
            return preg_match(self::SCHEMA_AT_START, $found['text'], $m) === 1 ? $m[1] : $code;
        }
        if ($code === 'generic-error' && strpos($found['step'], 'val-xml') === 0) {
            return 'not-wellformed';
        }
        if ($code === 'generic-error' && strpos($found['step'], 'val-xsd') === 0) {
            return 'schema-violation';
        }
        return $code;
    }

    /**
     * Betroffene Stelle aus einer Schema-Meldung, z. B. „cbc:ID“ (Attribut „schemeID“), oder ''.
     *
     * @param array<string, string> $words
     */
    private static function placeOf(string $rule, string $text, array $words): string
    {
        $quote = static function (string $name) use ($words): string {
            return $words['open'] . $name . $words['close'];
        };
        $plain = (string) preg_replace('/[ \t\r\n]++/', ' ', $text);
        $element = self::onlyName(self::ELEMENT, $plain);
        if ($element === null) {
            return '';
        }
        $place = $quote($element[2][0]);
        $attribute = preg_match(self::ABOUT_ATTRIBUTE, $rule) === 1 ? self::onlyName(self::ATTRIBUTE, $plain) : null;
        if ($attribute !== null) {
            return "$place ({$words['attribute']} {$quote($attribute[2][0])})";
        }
        $list = [];
        foreach (explode(', ', $element[3][0] ?? '') as $x) {
            if (preg_match(self::EXPECTED, $x, $m) !== 1) {
                return $place;
            }
            $list[] = $quote($m[1]);
        }
        $last = array_pop($list);
        if (count($list) > 5) {
            array_splice($list, 5, count($list), '…');
        }
        return "$place ({$words['expected']} " . ($list === [] ? '' : implode(', ', $list) . " {$words['or']} ") . "$last)";
    }

    /**
     * Erster Treffer, wenn alle Treffer denselben Namen nennen, sonst null.
     *
     * @return array<int, array{string, int}>|null
     */
    private static function onlyName(string $pattern, string $text): ?array
    {
        $first = null;
        $pos = 0;
        while (preg_match($pattern, $text, $m, PREG_OFFSET_CAPTURE, $pos) === 1) {
            if ($first !== null && $m[2][0] !== $first[2][0]) {
                return null;
            }
            $first = $first ?? $m;
            $pos = $m[0][1] + strlen($m[0][0]);
        }
        return $first;
    }

    /**
     * @param array{code: string, rule: string, level: string, places: array<string, string>} $entry
     * @param array<string, mixed>|null $info
     * @return array<string, mixed>
     */
    private static function message(array $entry, ?array $info, string $language): array
    {
        if ($info === null) {
            $text = self::$data['unknown'][$language];
        } elseif ($info['status'] === 'technical') {
            $text = self::$data['technical'][$language];
        } else {
            $text = $info[$language];
        }
        $words = self::$data['places'][$language];
        $affected = implode(', ', array_slice($entry['places'], 0, self::MAX_PLACES)) . (count($entry['places']) > self::MAX_PLACES ? " {$words['more']}" : '');
        $fields = [];
        foreach ($info['fields'] ?? [] as $id) {
            $f = self::$data['fields'][$id];
            $fields[] = ['id' => $id, 'name' => $f[$language], 'cii' => $f['cii'], 'ubl' => $f['ubl'], 'ublCreditNote' => $f['ublCreditNote']];
        }
        return [
            'code' => $entry['code'],
            'status' => $info['status'] ?? 'unknown',
            'level' => $entry['level'],
            'levelText' => self::$data['levels'][$language][$entry['level']],
            'missing' => $affected === '' ? $text['missing'] : "{$text['missing']} {$words['affected']} $affected.",
            'fix' => $text['fix'],
            'fields' => $fields,
            'original' => ($info['status'] ?? '') === 'schema' ? $entry['rule'] : ($info['original'] ?? null),
        ];
    }

    /**
     * Sucht die Meldungen in einem SVRL-Bericht und übergibt jede an $found. Ebenso im
     * Bericht des KoSIT-Validators, der die SVRL-Meldungen als <message> übernimmt,
     * ab Fassung 2.0 (CVR) als <detection>. Passt kein Szenario zur Rechnung, ist das
     * keine Meldung, sondern der Grund, warum es keine gibt (isReason).
     * Liest nur Tags, Attribute und Text; Kommentare, Verarbeitungsanweisungen und
     * Deklarationen (DOCTYPE, ENTITY …) werden übersprungen.
     *
     * @return string 'svrl', 'svrl-incomplete' oder 'text', wenn es kein solcher Bericht ist
     */
    private static function readReport(string $xml, callable $found): string
    {
        $isSvrl = false; // schematron-output gefunden
        $isKosit = false; // scenarioMatched oder noScenarioMatched gefunden
        $valid = ''; // KoSIT: Gesamturteil
        $isCvr = false; // KoSIT ab 2.0: Prüfschritt parse-document gefunden
        $top = 0; // CVR: Ebene des Elements reports
        $step = ''; // CVR: aktueller Prüfschritt
        $completed = false; // CVR: Prüfung bis zum Ende gelaufen
        $any = false; // mindestens eine Meldung gefunden
        $checked = false; // SVRL: mindestens eine Regel hat gegriffen
        $damaged = false;
        $depth = 0;
        $names = []; // offene Elemente je Ebene
        $current = null; // offene Meldung oder Einstellung
        // KoSIT vor 2.0: Code => Stufe. Der Validator stuft damit für sein Urteil um, in den Meldungen steht noch die alte Stufe.
        $customLevels = [];
        $isMessage = static function (string $name) use (&$isKosit, &$isCvr): bool {
            return $isCvr
                ? $name === 'detection'
                : $name === 'failed-assert' || $name === 'successful-report' || ($isKosit && ($name === 'message' || $name === 'customLevel'));
        };
        $finish = static function () use (&$current, &$customLevels, $found): void {
            if ($current !== null && $current['isSetting']) {
                $pos = 0;
                while (preg_match('/[^ \t\r\n]++/', $current['text'], $m, PREG_OFFSET_CAPTURE, $pos) === 1) {
                    $customLevels[$m[0][0]] = $current['flag'];
                    $pos = $m[0][1] + strlen($m[0][0]);
                }
            } elseif ($current !== null) {
                $custom = $customLevels[$current['id']] ?? '';
                $current['flag'] = $custom !== '' ? $custom : $current['flag'];
                $found($current);
            }
            $current = null;
        };
        $pos = 0;
        while (($lt = strpos($xml, '<', $pos)) !== false) {
            if ($current !== null) {
                $current['text'] .= substr($xml, $pos, $lt - $pos);
            }
            if (self::startsWith($xml, '<!--', $lt)) {
                $end = self::after($xml, '-->', $lt + 4);
            } elseif (self::startsWith($xml, '<![CDATA[', $lt)) {
                $end = self::after($xml, ']]>', $lt + 9);
                if ($current !== null && $end > 0) {
                    $current['text'] .= substr($xml, $lt + 9, $end - 3 - $lt - 9);
                }
            } elseif (self::startsWith($xml, '<?', $lt)) {
                $end = self::after($xml, '?>', $lt + 2);
            } elseif (self::startsWith($xml, '<!', $lt)) {
                $end = self::skipDeclaration($xml, $lt + 2);
            } elseif (self::startsWith($xml, '</', $lt)) {
                $end = self::after($xml, '>', $lt + 2);
                $fullName = self::nameAt($xml, $lt + 2);
                $name = self::withoutPrefix($fullName);
                // CVR: Hinter der Meldung steht noch der Fehlerbericht von Java.
                if ($isMessage($name) || ($isCvr && $name === 'message')) {
                    $finish();
                }
                if (!$isCvr && $name === 'noScenarioMatched') {
                    $found(['id' => 'no-scenario-matched', 'isReason' => true]);
                }
                $depth--;
                if ($depth < 0 || ($depth < self::MAX_DEPTH && $names[$depth] !== $fullName)) {
                    $damaged = true;
                }
                $rest = $lt + 2 + strlen($fullName);
                if ($end > 0 && preg_match(self::SPACE_ONLY, substr($xml, $rest, $end - 1 - $rest)) !== 1) {
                    $damaged = true;
                }
            } elseif (preg_match('/[A-Za-z_\x80-\xff]/', substr($xml, $lt + 1, 1)) === 1) {
                $fullName = self::nameAt($xml, $lt + 1);
                $name = self::withoutPrefix($fullName);
                $tag = [];
                $end = self::readTag($xml, $lt + 1 + strlen($fullName), $tag);
                if (isset($tag['damaged']) || preg_match(self::NAME, $fullName) !== 1) {
                    $damaged = true;
                }
                $closed = $end > 0 && $xml[$end - 2] === '/';
                $parents = $depth;
                if (!$closed) {
                    if ($depth < self::MAX_DEPTH) {
                        $names[$depth] = $fullName;
                    }
                    $depth++;
                }
                if ($name === 'schematron-output') {
                    $isSvrl = true;
                }
                if ($name === 'scenarioMatched' || $name === 'noScenarioMatched') {
                    $isKosit = true;
                }
                if ($name === 'report') {
                    $valid = $tag['valid='] ?? '';
                }
                if ($name === 'fired-rule') {
                    $checked = true;
                }
                // KoSIT: Die Regelprüfung wurde mit einem Fehler abgebrochen.
                if ($name === 'processingError' || ($isKosit && (($tag['class='] ?? '') === 'processing-errors' || ($tag['code='] ?? '') === 'PROCESSING_ERROR'))) {
                    $damaged = true;
                }
                // CVR: reports > report > metadata > creator nennt den Prüfschritt, reports > report > detection
                // die Befunde. Die Ebene zählt mit, denn der Bericht enthält auch die ganze Rechnung.
                if ($name === 'reports' && !$isCvr) {
                    $top = $parents;
                }
                if ($name === 'creator' && $parents === $top + 3) {
                    $step = $tag['name='] ?? '';
                    if ($step === 'parse-document') {
                        $isCvr = true;
                    }
                    if ($step === 'compute-conformance') {
                        $completed = true;
                    }
                }
                $code = $tag['code='] ?? '';
                if ($isMessage($name) && (!$isCvr || ($parents === $top + 2 && $code !== '' && ($step === 'apply-rules' || $code === (self::EARLY_FINDINGS[$step] ?? null))))) {
                    $finish();
                    $isSetting = $name === 'customLevel';
                    if (!$isSetting) {
                        $any = true;
                    }
                    [$id, $flag] = ['message' => ['code=', 'level='], 'customLevel' => ['', 'level='], 'detection' => ['code=', 'severity=']][$name] ?? ['id=', 'flag='];
                    $isReason = $isCvr && $step === 'detect-scenarios';
                    $current = ['id' => $tag[$id] ?? '', 'flag' => $tag[$flag] ?? '', 'step' => $tag['id='] ?? '', 'text' => '', 'isSetting' => $isSetting, 'isReason' => $isReason];
                    if ($closed) {
                        $finish();
                    }
                }
            } else {
                $damaged = true; // einzelnes "<" im Text
                $end = $lt + 1;
            }
            if ($end < 0) {
                $damaged = true; // Bericht bricht mittendrin ab
                break;
            }
            $pos = $end;
        }
        $finish();
        if ($isCvr) {
            return $completed && !$damaged && $depth === 0 ? 'svrl' : 'svrl-incomplete';
        }
        if (!$isSvrl && !$isKosit && !$any) {
            return 'text';
        }
        // KoSIT: nicht in Ordnung, aber keine Meldung? Dann wurden die Regeln nicht geprüft.
        if ($isKosit && !$any && $valid !== 'true') {
            $damaged = true;
        }
        // SVRL: Keine Regel hat gegriffen? Dann passen die Regeln nicht zur Rechnung, z. B. CII-Regeln für UBL.
        if (!$isKosit && !$any && !$checked) {
            $damaged = true;
        }
        return ($isSvrl || $isKosit) && !$damaged && $depth === 0 ? 'svrl' : 'svrl-incomplete';
    }

    private static function startsWith(string $xml, string $mark, int $at): bool
    {
        return substr_compare($xml, $mark, $at, strlen($mark)) === 0;
    }

    /** Ganzer Name des Elements, z. B. svrl:text. */
    private static function nameAt(string $xml, int $from): string
    {
        return substr($xml, $from, self::find($xml, self::NAME_END, $from) - $from);
    }

    /** Name ohne Präfix, z. B. text. */
    private static function withoutPrefix(string $name): string
    {
        $colon = strpos($name, ':');
        return $colon === false ? $name : substr($name, $colon + 1);
    }

    /** Position des nächsten Zeichens aus der Menge oder das Ende. */
    private static function find(string $xml, string $set, int $from): int
    {
        return $from + strcspn($xml, $set, $from);
    }

    /** Position hinter dem nächsten Vorkommen von $mark oder -1. */
    private static function after(string $xml, string $mark, int $from): int
    {
        $at = strpos($xml, $mark, $from);
        return $at === false ? -1 : $at + strlen($mark);
    }

    /**
     * Liest die ATTRIBUTES eines Tags ab der Position hinter dem Namen. Liefert die Position hinter ">" oder -1.
     * Ist das Tag kein gültiges XML, gilt $tag['damaged'].
     *
     * @param array<string, string> $tag
     */
    private static function readTag(string $xml, int $from, array &$tag): int
    {
        $pos = $from;
        while (true) {
            $at = self::find($xml, self::QUOTE_OR_END, $pos);
            $mark = $xml[$at] ?? '';
            if ($mark === '') {
                return -1;
            }
            $before = substr($xml, $pos, $at - $pos);
            if (preg_match($mark === '>' ? self::BEFORE_END : self::BEFORE_VALUE, $before) !== 1) {
                $tag['damaged'] = true;
            }
            if ($mark === '>') {
                return $at + 1;
            }
            $close = strpos($xml, $mark, $at + 1);
            if ($close === false) {
                return -1;
            }
            $name = str_replace([' ', "\t", "\r", "\n"], '', $before);
            if (isset($tag[$name])) {
                $tag['damaged'] = true; // doppelt
            }
            if (in_array($name, self::ATTRIBUTES, true)) {
                $tag[$name] = substr($xml, $at + 1, $close - $at - 1);
            }
            $pos = $close + 1;
        }
    }

    /**
     * Überspringt <!DOCTYPE …>, <!ENTITY …> usw. Liefert die Position dahinter oder -1.
     * Bei <!DOCTYPE … [ endet sie hinter der Klammer: Deren Inhalt liest readReport weiter.
     */
    private static function skipDeclaration(string $xml, int $from): int
    {
        $pos = $from;
        while ($pos >= 0) {
            $at = self::find($xml, self::DECLARATION_MARK, $pos);
            $mark = $xml[$at] ?? '';
            if ($mark === '') {
                return -1;
            }
            if ($mark === '[' || $mark === '>') {
                return $at + 1;
            }
            $pos = self::after($xml, $mark, $at + 1);
        }
        return -1;
    }
}

endif;
