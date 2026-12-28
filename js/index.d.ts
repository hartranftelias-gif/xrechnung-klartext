/** Stufe laut Prüfbericht; fehlt sie dort, die amtliche Stufe der Regel. */
export type Level = 'error' | 'warning' | 'info' | 'unknown';

/**
 * verified: Erklärung mit Testrechnungen an den amtlichen Prüfregeln belegt.
 * unverified: Erklärung nur aus dem amtlichen Regeltext abgeleitet.
 * technical: technische Regel, nur Originaltext und allgemeiner Hinweis.
 * schema: Aufbaufehler. Die Datei ist kein gültiges XML, verstößt gegen das XML-Schema, oder es passen keine Regeln.
 * unknown: Code steht in keinem der geprüften Regelwerke.
 */
export type Status = 'verified' | 'unverified' | 'technical' | 'schema' | 'unknown';

export interface Field {
  /** Feldnummer nach EN 16931, z. B. "BT-10" (Feld) oder "BG-16" (Gruppe). */
  id: string;
  name: string;
  /** XPath in CII (ZUGFeRD, Factur-X, XRechnung-CII). null: gibt es dort nicht. */
  cii: string | null;
  /** XPath in einer UBL-Rechnung. */
  ubl: string | null;
  /** XPath in einer UBL-Gutschrift. */
  ublCreditNote: string | null;
}

export interface Message {
  /** Regel-Code, z. B. "BR-DE-15". Leer, wenn der Bericht keine brauchbare Kennung nennt. */
  code: string;
  status: Status;
  level: Level;
  /** Stufe als Wort, z. B. "Fehler". */
  levelText: string;
  /** Was fehlt oder nicht stimmt. Bei Aufbaufehlern am Ende die betroffenen Elemente, wenn der Bericht sie nennt. */
  missing: string;
  /** Schritte zum Beheben. Leer bei unbekannten Codes. */
  fix: string[];
  /** Betroffene Felder, das wichtigste zuerst. Leer, wenn keine bekannt sind, z. B. bei cvc-Codes. */
  fields: Field[];
  /**
   * Amtlicher Regeltext, bei Aufbaufehlern die verletzte Regel, z. B. "cvc-complex-type.4" oder "not-wellformed".
   * null bei unbekannten Codes und bei PEPPOL-Codes (deren Originaltexte sind nicht enthalten).
   */
  original: string | null;
}

export interface Result {
  /**
   * svrl: Bericht (SVRL oder KoSIT-Validator) vollständig gelesen. Nur dann heißt eine leere Liste "keine Regel verletzt".
   * svrl-incomplete: Bericht abgeschnitten oder beschädigt, Prüfung abgebrochen oder keine Regel gegriffen, die Liste kann unvollständig sein.
   * text: anderes Format, Codes im Text gesucht.
   */
  format: 'svrl' | 'svrl-incomplete' | 'text';
  /** Jeder Code einmal, in der Reihenfolge des Berichts. Nur "schema-violation" kann mehrmals vorkommen, einmal je verletzter Regel. */
  messages: Message[];
  /**
   * Der Grund, warum messages leer ist, sonst null. Der code ist dann einer von diesen:
   * no-scenario-matched: Der KoSIT-Validator hat keine passenden Regeln gefunden und nichts geprüft.
   * no-code-found: Im Text steht kein erkennbarer Code. Das heißt nicht "keine Fehler".
   */
  reason: Message | null;
}

export interface Options {
  /** Sprache der Ausgabe, ohne Angabe 'de'. original bleibt immer in der Sprache des Regelwerks. */
  language?: 'de' | 'en';
}

/** Übersetzt einen Prüfbericht (SVRL-XML, XML-Bericht des KoSIT-Validators oder Text). */
export function translate(report: string | Uint8Array, options?: Options): Result;
