# Änderungen

## 0.2.0 (28.12.2026)

**Neu: Das Paket erklärt auch, warum eine Rechnung schon vor den Regeln scheitert.**

- Neuer `status` `schema` für Aufbaufehler: Verstöße gegen das XML-Schema (`cvc-…`, beim KoSIT-Validator 2.0 `schema-violation`) und Dateien, die kein gültiges XML sind. Auch in Text und Bildschirmausgabe.
- Nennt der Bericht das betroffene Element oder Attribut, steht es am Ende von `missing`.
- Neues Feld `reason` neben `format` und `messages`: der Grund, wenn die Liste leer ist. `no-scenario-matched` heißt, das Prüfprogramm hat keine passenden Regeln gefunden. `no-code-found` heißt, im Text steht kein erkennbarer Code.

**Was beim Umstieg von 0.1.0 anders ist**

- `cvc-…` und `schema-violation` hatten bisher den `status` `unknown`, eine leere Liste `fix` und `original: null`. Dasselbe gilt für `generic-error`, wenn die Datei kein gültiges XML ist oder ihr Aufbau nicht stimmt.
- Berichte des KoSIT-Validators 2.0 ergeben für kaputtes XML jetzt eine Meldung `not-wellformed`, bisher war die Liste leer.
- In Text zählen jetzt auch `cvc-…` und `schema-violation`.
- `schema-violation` kann mehrmals in `messages` stehen, einmal je verletzter Regel.
- Wer jeden `status` einzeln behandelt, muss `schema` ergänzen.

Alle anderen Codes, Texte und Felder sind gleich geblieben.

**Warum so gelöst**

- `code` bleibt, was im Bericht steht, z. B. `generic-error`. Was dahintersteckt, sagt `original`.
- „Keine passenden Regeln“ und „kein Code im Text“ sind keine Fehler aus dem Bericht. Deshalb stehen sie in `reason` und nicht in `messages`. So bleibt eine bisher leere Liste leer.
- Die Namen stehen im Text von `missing` und nicht in einem eigenen Feld. So behält eine Meldung ihre acht Felder, und vorhandene Programme zeigen die Namen sofort an.
- Namen kommen nur aus den festen Formulierungen, die Java auf Deutsch und Englisch benutzt. Passt eine Meldung nicht genau dazu, nennt das Paket keinen Namen.

## 0.1.0 (28.12.2026)

Erste Testversion.
