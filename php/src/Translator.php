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
 * xrechnung-klartext 0.1.0. Copyright 2026 die Autoren von xrechnung-klartext. Licensed under the EUPL-1.2, siehe LICENSE und LIZENZEN.md.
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
    // Der KoSIT-Validator kürzt Meldungen auf dem Bildschirm mit "...|", auch mitten im Code. So ein Code zählt nicht.
    private const CODE_IN_TEXT = '/(?:^|[^A-Za-z0-9_])(' . self::CODE . ')(?![A-Za-z0-9_]|-\d|(?:-[a-z]?)?\.{3}\|)/';
    private const CODE_AT_START = '/^[ \t\r\n]*\[(' . self::CODE . ')\]/';
    private const CODE_ONLY = '/^' . self::CODE . '$/D';
    private const VALID_ID = '/^[A-Za-z][A-Za-z0-9._-]{0,99}$/D';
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
     * @return array{format: string, messages: list<array<string, mixed>>}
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

        $levels = []; // Code => höchste Stufe, in der Reihenfolge des Berichts
        $add = static function (string $code, string $level) use (&$levels): void {
            if (!isset($levels[$code]) || self::RANK[$level] > self::RANK[$levels[$code]]) {
                $levels[$code] = $level;
            }
        };

        $format = self::readReport($text, static function (array $found) use ($add): void {
            $code = self::codeOf($found);
            $add($code, self::FLAGS[$found['flag']] ?? self::officialLevel($code));
        });
        if ($hasGap && $format === 'svrl') {
            $format = 'svrl-incomplete';
        }
        if ($format === 'text') {
            $text = (string) preg_replace([self::COLORS, self::TABLE_BREAK], '', $text);
            $pos = 0;
            while (preg_match(self::CODE_IN_TEXT, $text, $m, PREG_OFFSET_CAPTURE, $pos) === 1) {
                $code = self::normalize($m[1][0]);
                $add($code, self::officialLevel($code));
                $pos = $m[1][1] + strlen($m[1][0]);
            }
        }
        $messages = [];
        foreach ($levels as $code => $level) {
            $messages[] = self::message((string) $code, $level, $language);
        }
        return ['format' => $format, 'messages' => $messages];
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

    private static function officialLevel(string $code): string
    {
        return self::$data['codes'][$code]['level'] ?? 'unknown';
    }

    /**
     * Code einer Meldung. Manche Regelwerke vergeben eigene Kennungen und
     * nennen den amtlichen Code nur am Anfang des Textes: "[BR-02]-An Invoice …".
     *
     * @param array{id: string, flag: string, text: string} $found
     */
    private static function codeOf(array $found): string
    {
        $code = preg_match(self::VALID_ID, $found['id']) === 1 ? self::normalize($found['id']) : '';
        if (preg_match(self::CODE_ONLY, $code) === 1) {
            return $code;
        }
        return preg_match(self::CODE_AT_START, $found['text'], $m) === 1 ? self::normalize($m[1]) : $code;
    }

    /** @return array<string, mixed> */
    private static function message(string $code, string $level, string $language): array
    {
        $rule = self::$data['codes'][$code] ?? null;
        if ($rule === null) {
            $text = self::$data['unknown'][$language];
        } elseif ($rule['status'] === 'technical') {
            $text = self::$data['technical'][$language];
        } else {
            $text = $rule[$language];
        }
        $fields = [];
        foreach ($rule['fields'] ?? [] as $id) {
            $f = self::$data['fields'][$id];
            $fields[] = ['id' => $id, 'name' => $f[$language], 'cii' => $f['cii'], 'ubl' => $f['ubl'], 'ublCreditNote' => $f['ublCreditNote']];
        }
        return [
            'code' => $code,
            'status' => $rule['status'] ?? 'unknown',
            'level' => $level,
            'levelText' => self::$data['levels'][$language][$level],
            'missing' => $text['missing'],
            'fix' => $text['fix'],
            'fields' => $fields,
            'original' => $rule['original'] ?? null,
        ];
    }

    /**
     * Sucht die Meldungen in einem SVRL-Bericht und übergibt jede an $found. Ebenso im
     * Bericht des KoSIT-Validators, der die SVRL-Meldungen als <message> übernimmt,
     * ab Fassung 2.0 (CVR) als <detection>.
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
        $isMessage = static function (string $name) use (&$isKosit, &$isCvr, &$step): bool {
            return $isCvr
                ? $name === 'detection' && $step === 'apply-rules'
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
                if ($isMessage(self::withoutPrefix($fullName))) {
                    $finish();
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
                if ($isMessage($name) && (!$isCvr || ($parents === $top + 2 && ($tag['code='] ?? '') !== ''))) {
                    $finish();
                    $isSetting = $name === 'customLevel';
                    if (!$isSetting) {
                        $any = true;
                    }
                    [$id, $flag] = ['message' => ['code=', 'level='], 'customLevel' => ['', 'level='], 'detection' => ['code=', 'severity=']][$name] ?? ['id=', 'flag='];
                    $current = ['id' => $tag[$id] ?? '', 'flag' => $tag[$flag] ?? '', 'text' => '', 'isSetting' => $isSetting];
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
