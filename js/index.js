'use strict';

/*
 * Übersetzt Prüfberichte von E-Rechnungen (SVRL-XML, KoSIT-Bericht oder Text) in Klartext.
 * Gleicher Ablauf wie php/src/Translator.php: Änderungen immer in beiden Dateien.
 *
 * Der Bericht wird nur gelesen, nie ausgeführt: kein XML-Parser, keine Entitäten,
 * keine Netz- oder Dateizugriffe. Ausgewertet werden nur ASCII-Zeichen, deshalb
 * spielt die Zeichenkodierung des Berichts keine Rolle.
 *
 * xrechnung-klartext 0.1.0. Copyright 2026 die Autoren von xrechnung-klartext. Licensed under the EUPL-1.2, siehe LICENSE und LIZENZEN.md.
 */

const data = require('./fehlercodes.json');

const RANK = { unknown: 0, info: 1, warning: 2, error: 3 };
const FLAGS = new Map([
  ['fatal', 'error'],
  ['error', 'error'],
  ['warning', 'warning'],
  ['information', 'info'],
  ['info', 'info'],
]);

const CODE = '(?:PEPPOL-[A-Z0-9]{1,12}-[A-Z]{1,3}\\d{1,4}(?:-\\d)?|BR(?:-[A-Z]{1,6}){0,2}-\\d{1,3}(?:-[a-z])?|(?:CII|UBL)-[A-Z]{2}-\\d{1,4}|[A-Z]{2}-R-\\d{3}(?:-\\d)?)';
// Der KoSIT-Validator kürzt Meldungen auf dem Bildschirm mit "...|", auch mitten im Code. So ein Code zählt nicht.
const CODE_IN_TEXT = new RegExp(`(?:^|[^A-Za-z0-9_])(${CODE})(?![A-Za-z0-9_]|-\\d|(?:-[a-z]?)?\\.{3}\\|)`, 'g');
const CODE_AT_START = new RegExp(`^[ \\t\\r\\n]*\\[(${CODE})\\]`);
const CODE_ONLY = new RegExp(`^${CODE}$`);
const VALID_ID = /^[A-Za-z][A-Za-z0-9._-]{0,99}$/;
// Farben im Terminal: Steuerzeichen, die auch mitten im Code stehen können.
const COLORS = /\x1b\[[0-9;]*[A-Za-z]/g;
// Zeilenumbruch in dieser Tabelle, ebenfalls mitten im Code: Spalte 1 geht weiter, die Spalten 2 bis 4 sind leer.
// In Protokollen stehen davor noch ein Zeitstempel oder eigene Spalten (Docker Compose, loguru, NLog).
const TABLE_BREAK = /\|\r?\n(?:[^|\r\n]*\|){2,9} {7}\| {10}\| {10}\|/g;

const NAME_END = /[ \t\r\n/>]/g;
const QUOTE_OR_END = /["'>]/g;
const DECLARATION_MARK = /["'[>]/g;
const NAME = /^(?:[\w.\-\x80-\uffff]+:)?[\w.\-\x80-\uffff]+$/;
// Von so vielen Ebenen merkt sich readReport die Namen der offenen Elemente. Echte Berichte haben keine 50.
const MAX_DEPTH = 1000;
// Was in gültigem XML vor dem Wert eines Attributs und vor dem ">" stehen darf.
const BEFORE_VALUE = /^[ \t\r\n]+[\w:.\-\x80-\uffff]+[ \t\r\n]*=[ \t\r\n]*$/;
const BEFORE_END = /^[ \t\r\n]*\/?$/;
const SPACE_ONLY = /^[ \t\r\n]*$/;
const ATTRIBUTES = new Set(['id=', 'flag=', 'code=', 'level=', 'severity=', 'valid=', 'class=', 'name=']);

const RULES = new Map(Object.entries(data.codes));
// Schreibweise ohne führende Nullen -> amtlicher Code. Die CEN schreibt z. B. im
// Regeltext CII-SR-004, die Kennung derselben Regel ist aber CII-SR-04.
const SPELLINGS = new Map();
for (const code of RULES.keys()) {
  const key = withoutZeros(code);
  if (!SPELLINGS.has(key)) SPELLINGS.set(key, code);
}

/**
 * @param {string|Uint8Array} report Prüfbericht als SVRL-XML, KoSIT-Bericht oder Text
 * @param {{language?: 'de'|'en'}} [options] Sprache der Ausgabe, ohne Angabe Deutsch
 * @returns {{format: string, messages: object[]}}
 */
function translate(report, { language = 'de' } = {}) {
  if (!Object.keys(data.levels).includes(language)) throw new RangeError('language muss "de" oder "en" sein');
  let text = report;
  if (ArrayBuffer.isView(report)) text = bytesToText(report);
  if (typeof text !== 'string') throw new TypeError('report muss ein String oder Uint8Array sein');
  // UTF-16 enthält bei ASCII-Zeichen Nullbytes. Ohne sie bleibt lesbares ASCII übrig.
  // Mehr als fünf hintereinander gibt es in keiner Kodierung: Dort fehlt ein Stück der Datei.
  const hasGap = /\0{6}[^\0]/.test(text);
  text = text.replace(/\0+/g, '');

  const levels = new Map(); // Code -> höchste Stufe, in der Reihenfolge des Berichts
  const add = (code, level) => {
    if (!levels.has(code) || RANK[level] > RANK[levels.get(code)]) levels.set(code, level);
  };

  let format = readReport(text, (found) => {
    const code = codeOf(found);
    add(code, FLAGS.get(found.flag) || officialLevel(code));
  });
  if (hasGap && format === 'svrl') format = 'svrl-incomplete';
  if (format === 'text') {
    text = text.replace(COLORS, '').replace(TABLE_BREAK, '');
    CODE_IN_TEXT.lastIndex = 0;
    for (let m = CODE_IN_TEXT.exec(text); m; m = CODE_IN_TEXT.exec(text)) {
      const code = normalize(m[1]);
      add(code, officialLevel(code));
    }
  }
  return { format, messages: Array.from(levels, ([code, level]) => message(code, level, language)) };
}

/** Ein Zeichen je Byte. Ohne TextDecoder, denn der fehlt z. B. in Jest mit jsdom. */
function bytesToText({ buffer, byteOffset, byteLength }) {
  const bytes = new Uint8Array(buffer, byteOffset, byteLength);
  let text = '';
  for (let i = 0; i < bytes.length; i += 8192) text += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192));
  return text;
}

function withoutZeros(code) {
  return code.replace(/([^0-9])0+(?=[0-9])/g, '$1');
}

/** Amtliche Schreibweise des Codes oder der Code unverändert. */
function normalize(code) {
  // Genauer Treffer zuerst: CII-DT-010 und CII-DT-0010 sind verschiedene Regeln.
  return RULES.has(code) ? code : SPELLINGS.get(withoutZeros(code)) || code;
}

function officialLevel(code) {
  return RULES.has(code) ? RULES.get(code).level : 'unknown';
}

/**
 * Code einer Meldung. Manche Regelwerke vergeben eigene Kennungen und
 * nennen den amtlichen Code nur am Anfang des Textes: "[BR-02]-An Invoice …".
 */
function codeOf({ id, text }) {
  const code = VALID_ID.test(id) ? normalize(id) : '';
  if (CODE_ONLY.test(code)) return code;
  const m = CODE_AT_START.exec(text);
  return m ? normalize(m[1]) : code;
}

function message(code, level, language) {
  const rule = RULES.get(code);
  const text = (!rule ? data.unknown : rule.status === 'technical' ? data.technical : rule)[language];
  return {
    code,
    status: rule ? rule.status : 'unknown',
    level,
    levelText: data.levels[language][level],
    missing: text.missing,
    fix: text.fix.slice(),
    fields: ((rule && rule.fields) || []).map((id) => {
      const f = data.fields[id];
      return { id, name: f[language], cii: f.cii, ubl: f.ubl, ublCreditNote: f.ublCreditNote };
    }),
    original: rule ? rule.original : null,
  };
}

/**
 * Sucht die Meldungen in einem SVRL-Bericht und übergibt jede an found. Ebenso im
 * Bericht des KoSIT-Validators, der die SVRL-Meldungen als <message> übernimmt,
 * ab Fassung 2.0 (CVR) als <detection>.
 * Liest nur Tags, Attribute und Text; Kommentare, Verarbeitungsanweisungen und
 * Deklarationen (DOCTYPE, ENTITY …) werden übersprungen.
 *
 * @returns {'svrl'|'svrl-incomplete'|'text'} 'text', wenn es kein solcher Bericht ist
 */
function readReport(xml, found) {
  let isSvrl = false; // schematron-output gefunden
  let isKosit = false; // scenarioMatched oder noScenarioMatched gefunden
  let valid = ''; // KoSIT: Gesamturteil
  let isCvr = false; // KoSIT ab 2.0: Prüfschritt parse-document gefunden
  let top = 0; // CVR: Ebene des Elements reports
  let step = ''; // CVR: aktueller Prüfschritt
  let completed = false; // CVR: Prüfung bis zum Ende gelaufen
  let any = false; // mindestens eine Meldung gefunden
  let checked = false; // SVRL: mindestens eine Regel hat gegriffen
  let damaged = false;
  let depth = 0;
  const names = []; // offene Elemente je Ebene
  let current = null; // offene Meldung oder Einstellung
  // KoSIT vor 2.0: Code -> Stufe. Der Validator stuft damit für sein Urteil um, in den Meldungen steht noch die alte Stufe.
  const customLevels = new Map();
  const isMessage = (name) => (isCvr
    ? name === 'detection' && step === 'apply-rules'
    : name === 'failed-assert' || name === 'successful-report' || (isKosit && (name === 'message' || name === 'customLevel')));
  const finish = () => {
    if (current && current.isSetting) {
      for (const [code] of current.text.matchAll(/[^ \t\r\n]+/g)) customLevels.set(code, current.flag);
    } else if (current) {
      current.flag = customLevels.get(current.id) || current.flag;
      found(current);
    }
    current = null;
  };
  let pos = 0;
  for (;;) {
    const lt = xml.indexOf('<', pos);
    if (lt < 0) break;
    if (current) current.text += xml.slice(pos, lt);
    let end;
    if (xml.startsWith('<!--', lt)) {
      end = after(xml, '-->', lt + 4);
    } else if (xml.startsWith('<![CDATA[', lt)) {
      end = after(xml, ']]>', lt + 9);
      if (current && end > 0) current.text += xml.slice(lt + 9, end - 3);
    } else if (xml.startsWith('<?', lt)) {
      end = after(xml, '?>', lt + 2);
    } else if (xml.startsWith('<!', lt)) {
      end = skipDeclaration(xml, lt + 2);
    } else if (xml.startsWith('</', lt)) {
      end = after(xml, '>', lt + 2);
      const fullName = nameAt(xml, lt + 2);
      if (isMessage(withoutPrefix(fullName))) finish();
      depth--;
      if (depth < 0 || (depth < MAX_DEPTH && names[depth] !== fullName)) damaged = true;
      if (!SPACE_ONLY.test(xml.slice(lt + 2 + fullName.length, end - 1))) damaged = true;
    } else if (/[A-Za-z_\x80-\uffff]/.test(xml.charAt(lt + 1))) {
      const fullName = nameAt(xml, lt + 1);
      const name = withoutPrefix(fullName);
      const tag = {};
      end = readTag(xml, lt + 1 + fullName.length, tag);
      if (tag.damaged || !NAME.test(fullName)) damaged = true;
      const closed = end > 0 && xml.charAt(end - 2) === '/';
      const parents = depth;
      if (!closed) {
        if (depth < MAX_DEPTH) names[depth] = fullName;
        depth++;
      }
      if (name === 'schematron-output') isSvrl = true;
      if (name === 'scenarioMatched' || name === 'noScenarioMatched') isKosit = true;
      if (name === 'report') valid = tag['valid='];
      if (name === 'fired-rule') checked = true;
      // KoSIT: Die Regelprüfung wurde mit einem Fehler abgebrochen.
      if (name === 'processingError' || (isKosit && (tag['class='] === 'processing-errors' || tag['code='] === 'PROCESSING_ERROR'))) damaged = true;
      // CVR: reports > report > metadata > creator nennt den Prüfschritt, reports > report > detection
      // die Befunde. Die Ebene zählt mit, denn der Bericht enthält auch die ganze Rechnung.
      if (name === 'reports' && !isCvr) top = parents;
      if (name === 'creator' && parents === top + 3) {
        step = tag['name='];
        if (step === 'parse-document') isCvr = true;
        if (step === 'compute-conformance') completed = true;
      }
      if (isMessage(name) && (!isCvr || (parents === top + 2 && tag['code=']))) {
        finish();
        const isSetting = name === 'customLevel';
        if (!isSetting) any = true;
        const [id, flag] = { message: ['code=', 'level='], customLevel: ['', 'level='], detection: ['code=', 'severity='] }[name] || ['id=', 'flag='];
        current = { id: tag[id] || '', flag: tag[flag] || '', text: '', isSetting };
        if (closed) finish();
      }
    } else {
      damaged = true; // einzelnes "<" im Text
      end = lt + 1;
    }
    if (end < 0) {
      damaged = true; // Bericht bricht mittendrin ab
      break;
    }
    pos = end;
  }
  finish();
  if (isCvr) return completed && !damaged && depth === 0 ? 'svrl' : 'svrl-incomplete';
  if (!isSvrl && !isKosit && !any) return 'text';
  // KoSIT: nicht in Ordnung, aber keine Meldung? Dann wurden die Regeln nicht geprüft.
  if (isKosit && !any && valid !== 'true') damaged = true;
  // SVRL: Keine Regel hat gegriffen? Dann passen die Regeln nicht zur Rechnung, z. B. CII-Regeln für UBL.
  if (!isKosit && !any && !checked) damaged = true;
  return (isSvrl || isKosit) && !damaged && depth === 0 ? 'svrl' : 'svrl-incomplete';
}

/** Ganzer Name des Elements, z. B. svrl:text. */
function nameAt(xml, from) {
  return xml.slice(from, find(xml, NAME_END, from));
}

/** Name ohne Präfix, z. B. text. */
function withoutPrefix(name) {
  return name.slice(name.indexOf(':') + 1);
}

/** Position des nächsten Zeichens aus der Menge oder das Ende. */
function find(xml, set, from) {
  set.lastIndex = from;
  const m = set.exec(xml);
  return m ? m.index : xml.length;
}

/** Position hinter dem nächsten Vorkommen von mark oder -1. */
function after(xml, mark, from) {
  const at = xml.indexOf(mark, from);
  return at < 0 ? -1 : at + mark.length;
}

/** Liest die ATTRIBUTES eines Tags ab der Position hinter dem Namen. Liefert die Position hinter ">" oder -1. Ist das Tag kein gültiges XML, gilt tag.damaged. */
function readTag(xml, from, tag) {
  let pos = from;
  for (;;) {
    const at = find(xml, QUOTE_OR_END, pos);
    const mark = xml.charAt(at);
    if (mark === '') return -1;
    const before = xml.slice(pos, at);
    if (!(mark === '>' ? BEFORE_END : BEFORE_VALUE).test(before)) tag.damaged = true;
    if (mark === '>') return at + 1;
    const close = xml.indexOf(mark, at + 1);
    if (close < 0) return -1;
    const name = before.replace(/[ \t\r\n]+/g, '');
    if (name in tag) tag.damaged = true; // doppelt
    if (ATTRIBUTES.has(name)) tag[name] = xml.slice(at + 1, close);
    pos = close + 1;
  }
}

/**
 * Überspringt <!DOCTYPE …>, <!ENTITY …> usw. Liefert die Position dahinter oder -1.
 * Bei <!DOCTYPE … [ endet sie hinter der Klammer: Deren Inhalt liest readReport weiter.
 */
function skipDeclaration(xml, from) {
  let pos = from;
  while (pos >= 0) {
    const at = find(xml, DECLARATION_MARK, pos);
    const mark = xml.charAt(at);
    if (mark === '') return -1;
    if (mark === '[' || mark === '>') return at + 1;
    pos = after(xml, mark, at + 1);
  }
  return -1;
}

module.exports = { translate };
