#!/usr/bin/env bash
# Installiert das Paket in leeren Projekten und führt alle Beispiele aus den deutschen
# und englischen Anleitungen unverändert aus (nur /pfad/zu und /path/to werden ersetzt).
# Ohne Netz: npm und Composer fragen dabei nirgends nach dem Paket.
# Aufruf: werkzeuge/installation_pruefen.sh <bericht.xml>
set -euo pipefail
BERICHT=$(realpath "$1")
PAKET=$(cd "$(dirname "$0")/.." && pwd)
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
beispiel() { # datei sprache nummer -> Codeblock
  awk -v s="\`\`\`$2" -v n="$3" '$0==s{i++; an=(i==n); next} /^```/{an=0} an' "$1"
}
kommentar() { # datei: Text hinter dem letzten "// ", bis "…"
  grep '// ' "$1" | tail -1 | sed 's#.*// ##; s# *….*##'
}
erwartet() { # ausgabe beispieldatei
  [[ "$1" == "$(kommentar "$2")"* ]] || { echo "FALSCH: $1 – laut Anleitung: $(kommentar "$2")"; exit 1; }
  echo "ok: $1"
}
gleich() { # datei datei
  cmp "$1" "$2" || { echo "FALSCH: JavaScript und PHP geben Verschiedenes aus"; exit 1; }
  echo "ok: Ausgabe wie in JavaScript"
}

(cd "$PAKET" && npm pack --silent --pack-destination "$TMP" >/dev/null)
DATEI=$(ls "$TMP"/*.tgz)

pruefen() { # anleitung name-des-berichts
echo "== $1: JavaScript"
mkdir -p "$TMP/$1/js" "$TMP/$1/php" "$TMP/$1/ohne" "$TMP/$1/wp/vendor/xrechnung-klartext"
cd "$TMP/$1/js"
npm init -y >/dev/null
npm install --offline --silent --no-audit --no-fund "$DATEI"
grep -q "/$(basename "$DATEI") " "$PAKET/js/$1" || { echo "FALSCH: In js/$1 steht nicht $(basename "$DATEI")"; exit 1; }
ls node_modules node_modules/xrechnung-klartext | tr '\n' ' '; echo
cp "$BERICHT" "$2"
for n in 1 2 3; do beispiel "$PAKET/js/$1" js $n > beispiel$n.js; done
node beispiel1.js > ../js.txt; sed -n "1,${ZEILEN:-12}p" ../js.txt
erwartet "$(node beispiel2.js)" beispiel2.js
erwartet "$(node beispiel3.js)" beispiel3.js
echo "import { translate } from 'xrechnung-klartext'; if (translate('BR-01').messages.length !== 1) process.exit(1); console.log('ok: import als ES-Modul');" > esm.mjs
node esm.mjs

echo "== $1: PHP mit Composer"
cd "$TMP/$1/php"
beispiel "$PAKET/php/$1" json 1 | sed -E "s#/(pfad/zu|path/to)/xrechnung-klartext#$PAKET#" > composer.json
COMPOSER_DISABLE_NETWORK=1 composer update --quiet --no-interaction
ls vendor vendor/xrechnung-klartext/xrechnung-klartext | tr '\n' ' '; echo
cp "$BERICHT" "$2"
for n in 1 2 3 4; do beispiel "$PAKET/php/$1" php $n > beispiel$n.php; done
php beispiel1.php > ../php.txt
gleich ../js.txt ../php.txt
erwartet "$(php beispiel2.php)" beispiel2.php
erwartet "$(php beispiel4.php)" beispiel4.php

echo "== $1: PHP ohne Composer"
cd "$TMP/$1/ohne"
cp -r "$PAKET/php/src" "$PAKET/php/data" . ; cp "$BERICHT" "$2"
beispiel "$PAKET/php/$1" php 1 | sed "s#^require .*#require '$TMP/$1/ohne/src/Translator.php';#" > beispiel.php
php beispiel.php > ../ohne.txt
gleich ../js.txt ../ohne.txt

echo "== $1: WordPress-Beispiel mit nachgebauten WordPress-Funktionen"
cd "$TMP/$1/wp"
cp -r "$PAKET/php/src" "$PAKET/php/data" vendor/xrechnung-klartext/; cp "$BERICHT" "$2"
beispiel "$PAKET/php/$1" php 3 > plugin.php
cat > start.php <<'PHP'
<?php
define('ABSPATH', __DIR__);
$aktionen = [];
function esc_html($t) { return htmlspecialchars($t, ENT_QUOTES, 'UTF-8'); }
function get_user_locale() { return getenv('SPRACHE'); }
function add_action($name, $f) { $GLOBALS['aktionen'][$name] = $f; }
function add_management_page($titel, $menue, $recht, $kennung, $f) { $f(); }
require 'plugin.php';
$aktionen['admin_menu']();
PHP
SPRACHE=de_DE php start.php | cut -c1-300; echo
SPRACHE=en_US php start.php | cut -c1-200; echo
}

pruefen README.md bericht.xml
pruefen README.en.md report.xml
