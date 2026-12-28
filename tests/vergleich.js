'use strict';

/*
 * Liest Berichte aus Dateien, übersetzt sie ins Deutsche und Englische und schreibt
 * je Datei eine Zeile JSON.
 * Aufruf: node vergleich.js < liste-der-dateien   (php vergleich.php macht dasselbe)
 */
const fs = require('node:fs');
const { translate } = require('../js');

for (const file of fs.readFileSync(0, 'utf8').split('\n').filter(Boolean)) {
  const report = fs.readFileSync(file);
  process.stdout.write(`${JSON.stringify([file, translate(report), translate(report, { language: 'en' })])}\n`);
}
