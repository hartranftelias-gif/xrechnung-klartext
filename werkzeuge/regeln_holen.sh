#!/usr/bin/env bash
# Holt die offiziellen Prüfregeln (CEN, KoSIT, Peppol) und Werkzeuge in ein
# Arbeitsverzeichnis und kompiliert sie wie im KoSIT-Build.
# Aufruf: werkzeuge/regeln_holen.sh <arbeitsverzeichnis>
# Braucht: git, curl, java (11+), unzip, sha1sum, sha256sum
set -euo pipefail
ZIEL=${1:?Arbeitsverzeichnis fehlt}
mkdir -p "$ZIEL"; ZIEL=$(cd "$ZIEL" && pwd)

# Feste Stände: Nur diese Fassungen sind geprüft. Bei neuen Fassungen hier ändern.
CEN_COMMIT=07682d7185214989c903923664ae5cf233b4cf31      # 1.3.17.1 vom 20.12.2026 (BR-CO-09)
CEN_ALT="1.3.12 1.3.13 1.3.14.2 1.3.15 1.3.16 1.3.17"       # ältere Fassungen, neueste zuletzt
KOSIT_COMMIT=7e3ddbe                                     # XRechnung-Schematron 2.6.0
VISU_COMMIT=a144a93                                      # xrechnung-visualization (Pfade je BT/BG)
PEPPOL=https://raw.githubusercontent.com/OpenPEPPOL/peppol-bis-invoice-3/refs/heads/2026-Q2-QA2/rules/sch
MAVEN=https://repo1.maven.org/maven2

klonen() { # url verzeichnis commit
  [ -d "$ZIEL/quellen/$2/.git" ] || git clone -q "$1" "$ZIEL/quellen/$2"
  git -C "$ZIEL/quellen/$2" checkout -q "$3"
}
laden() { # url datei prüfsumme programm
  [ -s "$2" ] || curl -sSf --retry 5 --retry-delay 5 -o "$2" "$1"
  echo "$3  $2" | "$4" -c --quiet - || { echo "Prüfsumme falsch: $2" >&2; exit 1; }
}

mkdir -p "$ZIEL/quellen/peppol" "$ZIEL/jars" "$ZIEL/xslt" "$ZIEL/alt"
klonen https://github.com/ConnectingEurope/eInvoicing-EN16931 eInvoicing-EN16931 "$CEN_COMMIT"
klonen https://github.com/itplr-kosit/xrechnung-schematron xrechnung-schematron "$KOSIT_COMMIT"
klonen https://github.com/itplr-kosit/xrechnung-visualization xrechnung-visualization "$VISU_COMMIT"
laden "$PEPPOL/PEPPOL-EN16931-CII.sch" "$ZIEL/quellen/peppol/PEPPOL-EN16931-CII.sch" 7678c3cd4a219095ef5d4f2ece17e5d447eb92655e57a7d52290b35acfdc9dd8 sha256sum
laden "$PEPPOL/PEPPOL-EN16931-UBL.sch" "$ZIEL/quellen/peppol/PEPPOL-EN16931-UBL.sch" 62e5b67892f12755352d78b06f63229a02cc2eccc748677c56efbc8dbcb336e3 sha256sum
laden "$MAVEN/net/sf/saxon/Saxon-HE/12.8/Saxon-HE-12.8.jar" "$ZIEL/jars/Saxon-HE-12.8.jar" 40c34c6bee61f74b9583e3c4a0fee8c98852a8b4 sha1sum
laden "$MAVEN/org/xmlresolver/xmlresolver/5.2.2/xmlresolver-5.2.2.jar" "$ZIEL/jars/xmlresolver-5.2.2.jar" 152378e04ba01898847bf38fad5023c7d52f0c9d sha1sum
laden "$MAVEN/org/xmlresolver/xmlresolver/5.2.2/xmlresolver-5.2.2-data.jar" "$ZIEL/jars/xmlresolver-5.2.2-data.jar" 5624ede8b8e374979194acaae9f34cff23b62b3e sha1sum
laden "$MAVEN/name/dmaus/schxslt/schxslt/1.10.1/schxslt-1.10.1.jar" "$ZIEL/jars/schxslt-1.10.1.jar" daae9060a2b18b845fd15dfc1f238f9b68784d9b sha1sum
[ -d "$ZIEL/schxslt" ] || unzip -o -q -d "$ZIEL/schxslt" "$ZIEL/jars/schxslt-1.10.1.jar" 'xslt/*'

saxon() { java -cp "$ZIEL/jars/Saxon-HE-12.8.jar:$ZIEL/jars/xmlresolver-5.2.2.jar:$ZIEL/jars/xmlresolver-5.2.2-data.jar" net.sf.saxon.Transform "$@"; }

# KoSIT-Build nachstellen: Peppol-Regeln einmischen, danach nach XSLT übersetzen
K=$ZIEL/quellen/xrechnung-schematron B=$ZIEL/build
mkdir -p "$B/src" "$B/build/bis" "$B/build/schematron"
cp -r "$K/src/xsl" "$B/src/"
cp "$ZIEL/quellen/peppol/"*.sch "$B/build/bis/"
cp "$K/src/validation/schematron/common.sch" "$B/build/schematron/"
for V in CII UBL; do
  v=$(echo $V | tr 'A-Z' 'a-z')
  mkdir -p "$B/build/schematron/tmp" "$B/build/schematron/$v"
  cp "$K/src/validation/schematron/$v/XRechnung-$V-validation.sch" "$B/build/schematron/tmp/"
  saxon -s:"$B/build/schematron/tmp/XRechnung-$V-validation.sch" -xsl:"$B/src/xsl/peppol-into-xr.xsl" \
    -o:"$B/build/schematron/$v/XRechnung-$V-validation.sch" syntax=$V
  saxon -s:"$B/build/schematron/$v/XRechnung-$V-validation.sch" -xsl:"$ZIEL/schxslt/xslt/2.0/pipeline-for-svrl.xsl" \
    -o:"$ZIEL/xslt/xr-$v.xsl"
  cp "$ZIEL/quellen/eInvoicing-EN16931/$v/xslt/EN16931-$V-validation.xslt" "$ZIEL/xslt/cen-$v.xsl"
done

# Ältere CEN-Fassungen: für Codes, die inzwischen entfallen oder umbenannt sind, und für br_co_09.py
C=$ZIEL/quellen/eInvoicing-EN16931
for F in $CEN_ALT; do
  for V in CII UBL; do
    v=$(echo $V | tr 'A-Z' 'a-z')
    git -C "$C" show "validation-$F:$v/schematron/preprocessed/EN16931-$V-validation-preprocessed.sch" > "$ZIEL/alt/$F-$v.sch"
    git -C "$C" show "validation-$F:$v/xslt/EN16931-$V-validation.xslt" > "$ZIEL/alt/$F-$v.xsl"
  done
done
ls -l "$ZIEL/xslt" "$ZIEL/alt"
