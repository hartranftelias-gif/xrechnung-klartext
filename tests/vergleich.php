<?php

/* Gegenstück zu vergleich.js, siehe dort. */

declare(strict_types=1);

error_reporting(E_ALL);
set_error_handler(static function (int $no, string $msg, string $file, int $line): bool {
    throw new ErrorException($msg, 0, $no, $file, $line);
});

require __DIR__ . '/../php/src/Translator.php';

use XRechnungKlartext\Translator;

foreach (array_filter(explode("\n", stream_get_contents(STDIN))) as $file) {
    $report = file_get_contents($file);
    $result = [$file, Translator::translate($report), Translator::translate($report, 'en')];
    echo json_encode($result, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_LINE_TERMINATORS | JSON_THROW_ON_ERROR), "\n";
}
