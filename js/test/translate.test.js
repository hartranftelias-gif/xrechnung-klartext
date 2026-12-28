'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { translate } = require('..');
const cases = require('../../tests/faelle.json');

for (const c of cases) {
  test(c.name, () => {
    const report = c.base64 === undefined ? c.report : Buffer.from(c.base64, 'base64');
    const result = translate(report);
    assert.equal(result.format, c.format);
    assert.deepEqual(result.messages.map((m) => [m.code, m.level]), c.messages);
    for (const m of result.messages) {
      assert.equal(m.original === null, m.status === 'unknown' || m.code.startsWith('PEPPOL-'));
      assert.doesNotMatch(JSON.stringify([m.code, m.missing, m.fix, m.fields]), /<|passwd|root:|lollol/);
    }
  });
}

test('vollständige Ausgabe einer erklärten Regel', () => {
  const [m] = translate('BR-DE-15').messages;
  assert.deepEqual(Object.keys(m), ['code', 'status', 'level', 'levelText', 'missing', 'fix', 'fields', 'original']);
  assert.equal(m.levelText, 'Fehler');
  assert.match(m.missing, /Käuferreferenz/);
  assert.ok(m.fix.length >= 1);
  assert.deepEqual(m.fields, [{
    id: 'BT-10',
    name: 'Käuferreferenz (bei Behörden: Leitweg-ID)',
    cii: '/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:BuyerReference',
    ubl: '/ubl:Invoice/cbc:BuyerReference',
    ublCreditNote: '/cn:CreditNote/cbc:BuyerReference',
  }]);
  assert.equal(m.original, '[BR-DE-15] Das Element "Buyer reference" (BT-10) muss übermittelt werden.');
});

test('technische Regel: Originaltext und allgemeiner Hinweis', () => {
  const [m] = translate('CII-SR-001').messages;
  assert.equal(m.status, 'technical');
  assert.equal(m.original, '[CII-SR-001] - SpecifiedTransactionID should not be present');
  assert.match(m.missing, /Technische Regel/);
  assert.ok(m.fix.length >= 1);
  assert.deepEqual(m.fields, []);
});

test('unbekannter Code: nichts erfunden', () => {
  const [m] = translate('BR-DE-99').messages;
  assert.deepEqual([m.code, m.status, m.level, m.levelText], ['BR-DE-99', 'unknown', 'unknown', 'unbekannt']);
  assert.match(m.missing, /[Uu]nbekannt/);
  assert.deepEqual([m.fix, m.fields, m.original], [[], [], null]);
});

test('englische Ausgabe', () => {
  const m = translate('BR-DE-15 CII-SR-001 BR-DE-99', { language: 'en' }).messages;
  assert.deepEqual(m.map((x) => x.levelText), ['Error', 'Warning', 'unknown']);
  assert.match(m[0].missing, /^The buyer reference is missing\./);
  assert.ok(m[0].fix.length >= 1);
  assert.equal(m[0].fields[0].name, 'Buyer reference');
  assert.match(m[1].missing, /^Technical rule/);
  assert.match(m[2].missing, /^Unknown code/);
  assert.equal(m[0].original, translate('BR-DE-15').messages[0].original); // bleibt in der Sprache des Regelwerks
  assert.deepEqual(translate('BR-DE-15', { language: 'de' }), translate('BR-DE-15'));
  assert.deepEqual(translate('BR-DE-15', {}), translate('BR-DE-15'));
});

test('unbekannte Sprache wird abgelehnt', () => {
  for (const language of ['fr', 'de_DE', 'DE', '', null, '__proto__', 'constructor']) {
    assert.throws(() => translate('BR-01', { language }), { name: 'RangeError', message: /language/ });
  }
});

test('Ergebnis verändern wirkt nicht auf den nächsten Aufruf', () => {
  const first = translate('BR-DE-15');
  const copy = structuredClone(first);
  first.messages[0].fix.push('x');
  first.messages[0].fields[0].name = 'x';
  assert.deepEqual(translate('BR-DE-15'), copy);
});

test('falscher Typ wird abgelehnt', () => {
  for (const x of [undefined, null, 1, {}, ['BR-01']]) assert.throws(() => translate(x), { name: 'TypeError', message: /report/ });
});

const rules = require('../../daten/regeln.json').regeln;

test('Bytes gehen auch ohne TextDecoder, z. B. in Jest mit jsdom', () => {
  const decoder = globalThis.TextDecoder;
  globalThis.TextDecoder = undefined;
  try {
    const all = Uint8Array.from({ length: 100000 }, (_, i) => i % 256);
    const report = Buffer.concat([all, Buffer.from(' BR-DE-15 '), all]);
    assert.deepEqual(translate(report), translate('BR-DE-15'));
    // Größer als ein Stück der Umwandlung: nichts doppelt, nichts verloren
    const svrl = `<schematron-output>${'<failed-assert id="BR-01"/>'.repeat(1000)}</schematron-output>`;
    assert.deepEqual(translate(Buffer.from(svrl)), translate(svrl));
    assert.equal(translate(svrl).format, 'svrl');
    // Ausschnitt aus einem größeren Puffer
    assert.deepEqual(translate(report.subarray(all.length, all.length + 10)), translate('BR-DE-15'));
  } finally {
    globalThis.TextDecoder = decoder;
  }
});

test('jede Regel ist in beiden Sprachen erklärt', () => {
  const codes = Object.keys(rules).join(' ');
  const de = translate(codes).messages;
  const en = translate(codes, { language: 'en' }).messages;
  de.forEach((m, i) => {
    const e = en[i];
    assert.deepEqual([e.code, e.status, e.level, e.original], [m.code, m.status, m.level, m.original]);
    assert.deepEqual(e.fields.map((f) => [f.id, f.cii, f.ubl]), m.fields.map((f) => [f.id, f.cii, f.ubl]));
    assert.equal(e.fix.length, m.fix.length, m.code);
    assert.notEqual(e.missing, m.missing, m.code);
    assert.ok(m.fix.length >= 1, m.code);
    for (const x of [m, e]) {
      for (const text of [x.missing, ...x.fix]) assert.match(text, /^\S.*[.0-9]$/s, m.code);
    }
    const english = [e.missing, ...e.fix, ...e.fields.map((f) => f.name)].join(' ').replace(/"[^"]*"/g, '');
    assert.doesNotMatch(english, /[äöüßÄÖÜ„“]|\b(der|die|das|und|oder|nicht|fehlt|angeben)\b/, m.code);
  });
});

test('jeder amtliche Code wird erkannt, als Text und als Kennung', () => {
  const codes = Object.keys(rules);
  assert.ok(codes.length > 1600);
  const asText = translate(codes.join('\n')).messages;
  const asSvrl = translate(`<schematron-output>${codes.map((c) => `<failed-assert id="${c}"/>`).join('')}</schematron-output>`).messages;
  assert.deepEqual(asText.map((m) => m.code), codes);
  assert.deepEqual(asSvrl, asText);
  for (const m of asText) {
    assert.notEqual(m.status, 'unknown', m.code);
    assert.equal(m.status === 'technical', /^(CII|UBL)-/.test(m.code), m.code);
    // Von Peppol nur Kennung, Stufe und eigene Erklärung: Für die Originaltexte gibt es keine Lizenz.
    assert.deepEqual([m.original === null, Object.keys(rules[m.code].text).length === 0], Array(2).fill(m.code.startsWith('PEPPOL-')), m.code);
    for (const text of Object.values(rules[m.code].text)) {
      const plain = (t) => t.replace(/[^\p{L}\p{N}]/gu, '').toLowerCase();
      assert.ok(plain(m.original).includes(plain(text)), `${m.code}: Originaltext fehlt`);
    }
  }
});

const SVRL = ['<svrl:schematron-output xmlns:svrl="http://purl.oclc.org/dsdl/svrl">', '</svrl:schematron-output>'];

test('riesiger SVRL-Bericht (200.000 Meldungen)', () => {
  const one = '<svrl:failed-assert id="BR-01" flag="fatal" location="/a[1]"><svrl:text>[BR-01]-x</svrl:text></svrl:failed-assert>\n';
  const start = Date.now();
  const r = translate(SVRL[0] + one.repeat(200000) + one.replaceAll('BR-01', 'BR-02') + SVRL[1]);
  assert.deepEqual(r.messages.map((m) => m.code), ['BR-01', 'BR-02']);
  assert.equal(r.format, 'svrl');
  assert.ok(Date.now() - start < 10000, 'zu langsam');
});

test('mehr als 1.000 Ebenen', () => {
  const deep = (last) => SVRL[0] + '<svrl:failed-assert id="BR-01" flag="fatal"/>' + '<a>'.repeat(1500) + '</a>'.repeat(1499) + last + SVRL[1];
  assert.equal(translate(deep('</a>')).format, 'svrl');
  assert.equal(translate(deep('</b>')).format, 'svrl-incomplete');
});

test('riesige bösartige Eingaben bleiben schnell', () => {
  const n = 5_000_000;
  const inputs = {
    'Leerzeichen': ' '.repeat(n),
    'Kleiner-Zeichen': '<'.repeat(n),
    'offenes Tag': '<a ' + 'b '.repeat(n / 2),
    'ein langes Attribut': SVRL[0] + '<svrl:failed-assert id="' + 'a'.repeat(n) + '" flag="fatal"/>' + SVRL[1],
    'viele Nullen': 'BR-' + '0'.repeat(n),
    'Nullen als Kennung': SVRL[0] + '<svrl:failed-assert id="B-' + '0'.repeat(n) + '"/>' + SVRL[1],
    'fast ein Code': 'BR-DE-'.repeat(n / 6),
    'tief verschachtelt': SVRL[0] + '<a>'.repeat(n / 3),
    'Leerraum vor der Klammer': SVRL[0] + '<svrl:failed-assert>' + ' '.repeat(n) + '</svrl:failed-assert>' + SVRL[1],
    'Doctype ohne Ende': '<!DOCTYPE a [' + '<!ENTITY a "b">'.repeat(n / 15),
    'Nullbytes': '\0'.repeat(n),
  };
  for (const [name, input] of Object.entries(inputs)) {
    const start = Date.now();
    translate(input);
    assert.ok(Date.now() - start < 5000, `${name}: ${Date.now() - start} ms`);
  }
});

// Aufbaufehler: Die Rechnung scheitert schon vor den Geschäftsregeln. Je Meldung: Code, Status, Stufe,
// bei Status "schema" auch die verletzte Regel (original) und die im Text genannte Stelle.
const structureCases = require('../../tests/aufbau.json');
const short = (m, label) => m && [m.code, m.status, m.level, ...(m.status === 'schema' ? [m.original, affected(m, label)] : [])];
const affected = (m, label) => (new RegExp(` ${label}: (.+)\\.$`, 's').exec(m.missing) || [null, null])[1];
const quoted = (text) => (text || '').match(/[„"][^„“"]+[“"]/g)?.map((x) => x.slice(1, -1)) ?? [];

for (const c of structureCases) {
  test(`Aufbau: ${c.name}`, () => {
    const de = translate(c.report);
    const en = translate(c.report, { language: 'en' });
    assert.equal(de.format, c.format);
    assert.deepEqual(de.messages.map((m) => short(m, 'Betroffen')), c.messages);
    assert.deepEqual(short(de.reason, 'Betroffen'), c.reason);
    assert.deepEqual(Object.keys(de), ['format', 'messages', 'reason']);
    // Englisch: dieselben Codes, Stufen und Namen
    const same = (m, label) => m && [m.code, m.status, m.level, m.original, m.fix.length, quoted(affected(m, label))];
    assert.deepEqual(en.messages.map((m) => same(m, 'Affected')), de.messages.map((m) => same(m, 'Betroffen')));
    assert.deepEqual(same(en.reason, 'Affected'), same(de.reason, 'Betroffen'));
    for (const [result, more] of [[de, /weitere Fehler/], [en, /further errors/]]) {
      for (const m of [...result.messages, result.reason]) {
        if (!m) continue;
        assert.deepEqual(Object.keys(m), ['code', 'status', 'level', 'levelText', 'missing', 'fix', 'fields', 'original']);
        assert.doesNotMatch(JSON.stringify([m.code, m.missing, m.fix, m.fields]), /[<>]|script/);
        if (m.status !== 'schema') continue;
        assert.ok(m.fix.length >= 2, m.code);
        assert.match(m.fix[m.fix.length - 1], more); // Danach können weitere Fehler auftauchen
      }
    }
  });
}

test('jeder erklärte Aufbaufehler hat eigene Texte in beiden Sprachen', () => {
  const { codes, reasons } = require('../../daten/aufbaufehler.json');
  const own = Object.keys(codes).filter((code) => code.startsWith('cvc-'));
  assert.ok(own.length >= 15);
  const text = own.join('\n') + '\ncvc-neu.7';
  const [de, en] = ['de', 'en'].map((language) => {
    const messages = translate(text, { language }).messages;
    assert.deepEqual(messages.map((m) => [m.code, m.status, m.level]), [...own, 'cvc-neu.7'].map((code) => [code, 'schema', 'error']));
    const general = messages.pop(); // Codes ohne eigene Erklärung bekommen den allgemeinen Hinweis
    assert.equal(general.missing, translate('schema-violation', { language }).messages[0].missing);
    for (const m of messages) assert.notEqual(m.missing, general.missing, m.code);
    return [...messages, general, ...Object.keys(reasons).map((name) => (name === 'no-code-found' ? translate('', { language }).reason
      : translate('<r><noScenarioMatched></noScenarioMatched></r>', { language }).reason))];
  });
  assert.equal(de.length, en.length);
  de.forEach((m, i) => {
    assert.notEqual(en[i].missing, m.missing, m.code);
    assert.equal(en[i].fix.length, m.fix.length, m.code);
    for (const x of [m, en[i]]) for (const t of [x.missing, ...x.fix]) assert.match(t, /^\S.*[.0-9]$/s, m.code);
    assert.doesNotMatch([en[i].missing, ...en[i].fix].join(' ').replace(/"[^"]*"/g, ''), /[äöüßÄÖÜ„“]|\b(der|die|das|und|oder|nicht|fehlt|angeben)\b/, m.code);
  });
});

test('riesige bösartige Aufbaufehler bleiben schnell und richtig', () => {
  for (const c of require('../../tests/aufbau-gross.json')) {
    const input = c.parts.map(([part, count]) => part.repeat(count)).join('');
    const start = Date.now();
    const r = translate(input);
    assert.ok(Date.now() - start < 5000, `${c.name}: ${Date.now() - start} ms`);
    assert.deepEqual([r.format, r.messages.map((m) => [m.code, affected(m, 'Betroffen')])], [c.format, c.messages], c.name);
  }
  const many = Array.from({ length: 200000 }, (_, i) => `cvc-complex-type.4: element 'a${i}'`).join('\n');
  assert.equal(affected(translate(many).messages[0], 'Betroffen'), '„a0“, „a1“, „a2“, „a3“, „a4“, „a5“, „a6“, „a7“, „a8“, „a9“ und weitere');
});

test('viele verschiedene erfundene Codes passen in den Speicher', () => {
  const letter = (n) => String.fromCharCode(97 + Math.floor(n) % 26);
  const codes = Array.from({ length: 170000 }, (_, i) => `cvc-${letter(i)}${letter(i / 26)}${letter(i / 676)}.${Math.floor(i / 17576)}`);
  assert.deepEqual(translate(codes.join(' ')).messages.map((m) => m.code), codes);
});
