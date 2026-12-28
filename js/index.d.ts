/** Stufe laut Prüfbericht; fehlt sie dort, die amtliche Stufe der Regel. */
export type Level = 'error' | 'warning' | 'info' | 'unknown';

/**
 * verified: Erklärung mit Testrechnungen an den amtlichen Prüfregeln belegt.
 * unverified: Erklärung nur aus dem amtlichen Regeltext abgeleitet.
 * technical: technische Regel, nur Originaltext und allgemeiner Hinweis.
 * unknown: Code steht in keinem der geprüften Regelwerke.
 */
export type Status = 'verified' | 'unverified' | 'technical' | 'unknown';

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
  /** Was fehlt oder nicht stimmt. */
  missing: string;
  /** Schritte zum Beheben. Leer bei unbekannten Codes. */
  fix: string[];
  /** Betroffene Felder, das wichtigste zuerst. */
  fields: Field[];
  /** Amtlicher Regeltext. null bei unbekannten Codes und bei PEPPOL-Codes (deren Originaltexte sind nicht enthalten). */
  original: string | null;
}

export interface Result {
  /**
   * svrl: Bericht (SVRL oder KoSIT-Validator) vollständig gelesen. Nur dann heißt eine leere Liste "keine Regel verletzt".
   * svrl-incomplete: Bericht abgeschnitten oder beschädigt, Prüfung abgebrochen oder keine Regel gegriffen, die Liste kann unvollständig sein.
   * text: anderes Format, Codes im Text gesucht.
   */
  format: 'svrl' | 'svrl-incomplete' | 'text';
  /** Jeder Code einmal, in der Reihenfolge des Berichts. */
  messages: Message[];
}

export interface Options {
  /** Sprache der Ausgabe, ohne Angabe 'de'. original bleibt immer in der Sprache des Regelwerks. */
  language?: 'de' | 'en';
}

/** Übersetzt einen Prüfbericht (SVRL-XML, XML-Bericht des KoSIT-Validators oder Text). */
export function translate(report: string | Uint8Array, options?: Options): Result;
