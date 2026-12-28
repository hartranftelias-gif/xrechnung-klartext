#!/usr/bin/env python3
"""Erzeugt neue, zufällig verfremdete Berichte und prüft die Übersetzung.

Aufruf: python3 -I werkzeuge/zufallseingaben.py <berichte-ordner> <startzahl> <anzahl> <zielordner>
Gleiche Startzahl = gleiche Eingaben. Geprüft wird:
- JavaScript und PHP liefern Byte für Byte dasselbe und brechen nie ab.
- Änderungen, die am Inhalt nichts ändern (Kodierung, Kommentare, Reihenfolge der
  Attribute, Doppelungen, DOCTYPE mit Entitäten …), ändern das Ergebnis nicht.
- Abgeschnittene Berichte und solche mit einem Block aus Nullbytes gelten nie als vollständig.
- Fehlt ein Stück aus der Mitte und damit eine Meldung, gilt der Bericht nicht als vollständig.
  Ausnahme: Der Rest ist noch gültiges XML. Dann ist die Lücke nicht zu erkennen.
- Kein Inhalt des Berichts gelangt in die Ausgabe, außer geprüften Codes und bei
  Aufbaufehlern höchstens zehn Stellen aus einfachen Namen.
"""
import json
import os
import random
import re
import subprocess
import sys
import time

from lxml import etree

PAKET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XXE = ('<!DOCTYPE x [\n<!ENTITY a SYSTEM "file:///etc/passwd">\n<!ENTITY b "<svrl:failed-assert id=\'BR-77\'/>">\n'
       '<!ENTITY % p PUBLIC "x" "http://127.0.0.1:1/x.dtd"> %p;\n<!-- ]> " \' -->\n<!ATTLIST x y CDATA "]>">\n<?x ]?>\n]>\n')
HTML = ["<script>alert(document.cookie)</script>", "<img src=x onerror=alert(1)>", "\"><svg/onload=alert(1)>", "javascript:alert(1)",
        "<iframe src='//evil.example'></iframe>", "{{constructor.constructor('alert(1)')()}}", "'; DROP TABLE x; --", "<?php system('id'); ?>", "${7*7}", "%00", "\u202e\u0000"]


# Der einzige Satz mit Inhalten aus dem Bericht
NAME = "„(?:[A-Za-z_][A-Za-z0-9_.-]{0,99}:)?[A-Za-z_][A-Za-z0-9_.-]{0,99}“"
STELLE = rf"{NAME}(?: \((?:Attribut {NAME}|dort erwartet: (?:(?:{NAME}, ){{0,4}}{NAME}(?:, …)? oder )?{NAME})\))?"
BETROFFEN = re.compile(rf" Betroffen: {STELLE}(?:(?:, {STELLE}){{0,8}}|(?:, {STELLE}){{9}}(?: und weitere)?)\.$")


def kosit(t):
    return "<rep:report" in t


def cvr(t):
    """Bericht des KoSIT-Validators ab 2.0, dort haben die Elemente kein Präfix."""
    return "<reports " in t


def tags(t):
    return "rep:(?:message|report)" if kosit(t) else "detection|creator|reports" if cvr(t) else "svrl:(?:failed-assert|successful-report)"


# --- gleicher Inhalt, andere Form -> gleiches Ergebnis -------------------------------------------
def ohne_deklaration(t):
    return re.sub(r"^\ufeff?\s*<\?xml.*?\?>", "", t, flags=re.S)


def kodierung(r, t):
    k = r.choice(["utf-16-le", "utf-16-be", "utf-16", "utf-32-le", "utf-32-be", "utf-8-sig", "iso-8859-1", "iso-8859-15", "cp1252", "mac-roman", "utf-8"])
    falsch = r.choice(["UTF-8", "UTF-16", "ISO-8859-1", "x-unbekannt", ""])  # Angabe darf auch gelogen sein
    return f'<?xml version="1.0" encoding="{falsch}"?>\n{ohne_deklaration(t)}'.encode(k, errors="replace")


def nur_ascii(t):
    """UTF-16 wird nur über ASCII-Zeichen gelesen, siehe translate() in js/index.js.
    Andere Zeichen nicht streichen, sonst entstehen aus Namen mit Umlauten andere Namen."""
    return re.sub(r"[^\x00-\x7f]", "\x7f", t)


def kommentare(r, t):
    stellen = [m.start() for m in re.finditer(r"<rep:" if kosit(t) else r"<(?:report|metadata|detection|message)\b" if cvr(t) else r"<svrl:", t)]
    for s in sorted(r.sample(stellen, min(20, len(stellen))), reverse=True):
        t = t[:s] + r.choice(["<!-- <svrl:failed-assert id=\"BR-77\"/> -->", "<!---->", "<?x <svrl:failed-assert id=\"BR-77\"?>", "\n\t ", "<!-- ' \" > -->"]) + t[s:]
    return t


def attribute(r, t):
    def um(m):
        teile = re.findall(r'[\w:]+="[^"]*"', m.group(2))
        r.shuffle(teile)
        neu = []
        for x in teile:
            name, wert = x.split("=", 1)
            if "'" not in wert and r.random() < .5:
                wert = "'" + wert[1:-1] + "'"
            neu.append(name + r.choice(["=", " =", "= ", " \n=\t"]) + wert)
        return "<" + m.group(1) + "".join(r.choice([" ", "\n", "\t  "]) + x for x in neu) + r.choice(["", " ", "\n"]) + m.group(3) + ">"
    return re.sub("<(" + tags(t) + r')((?:\s+[\w:]+="[^"]*")*)\s*(/?)>', um, t)


def praefix(r, t):
    neu = r.choice(["s", "SVRL", "ns0", "a.b-c", "_x", ""])
    if cvr(t):
        namen = "reports|report|metadata|creator|detection|message|context|location|timestamp|validator|document"
        return re.sub(rf"(</?)({namen})(?=[\s/>])", rf"\g<1>{neu}:\2", t).replace('<' + neu + ':reports xmlns="', '<' + neu + ':reports xmlns:' + neu + '="') if neu else t
    alt = "rep" if kosit(t) else "svrl"
    return re.sub(rf"(</?){alt}:", rf"\g<1>{neu}:" if neu else r"\1", t).replace("xmlns:" + alt, "xmlns:" + neu if neu else "xmlns")


def meldungstext(t, neu):
    """Ersetzt den Text jeder Meldung durch neu(text)."""
    muster = (r"(<rep:message\b[^>]*[^/]>)([^<]*)(</rep:message>)" if kosit(t) else r"(<message>)([^<]*)(</message>)" if cvr(t)
              else r"(<svrl:text>)([^<]*)(</svrl:text>)")
    return re.sub(muster, lambda m: m.group(1) + neu(m.group(2)) + m.group(3), t)


GLEICH = {
    "kodierung": lambda r, t: kodierung(r, nur_ascii(t)),
    "kommentare": kommentare,
    "attribute": attribute,
    "praefix": praefix,
    "entitaeten": lambda r, t: '<?xml version="1.0"?>\n' + XXE + ohne_deklaration(t),
    "doppelt": lambda r, t: t + "\n" + ohne_deklaration(t) * r.randint(1, 4),
    "zeilenenden": lambda r, t: t.replace("\n", r.choice(["\r\n", "\r", "\n\n", " "])),
    "eingebettet": lambda r, t: "<bericht>\n<kopf>BR-77 &lt;BR-78&gt;</kopf>" + ohne_deklaration(t) + "<fuss>BR-79</fuss></bericht>",
    "cdata": lambda r, t: meldungstext(t, lambda x: "<![CDATA[" + x.replace("]]>", "") + "<svrl:failed-assert id='BR-77'><rep:message code='BR-78'>]]>"),
    "loeschen-text": lambda r, t: meldungstext(t, lambda x: ""),
}


# --- beschädigt -> nur: kein Absturz, beide gleich ------------------------------------------------
def abschneiden(r, t):
    ende = t.rstrip().rfind("</")
    return t[:r.randrange(0, max(1, ende))]


def mitte_entfernen(r, t):
    a = r.randrange(len(t))
    return t[:a] + t[a + r.choice([1, 10, 100, 1024, 4096, 8192]):]


def nullblock(r, t):
    a = r.randrange(max(1, t.rstrip().rfind("</")))
    n = r.choice([6, 512, 4096])
    return t[:a] + "\0" * n + t[a + n:] + "\n"


def gueltiges_xml(datei):
    try:
        etree.parse(datei, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=True))
        return True
    except etree.XMLSyntaxError:
        return False


def bytes_kippen(r, t):
    b = bytearray(t.encode())
    for _ in range(r.randint(1, 60)):
        if b:
            b[r.randrange(len(b))] = r.randrange(256)
    return bytes(b)


def zeichen_einstreuen(r, t):
    for _ in range(r.randint(1, 30)):
        s = r.randrange(len(t) + 1)
        t = t[:s] + r.choice(["<", ">", '"', "'", "&", "]]>", "<!--", "-->", "<![CDATA[", "<!DOCTYPE ", "<?", "?>", "[", "]", "</", "/>", "\0", "\x0b", "\u2028", "\ufeff", "é", "BR-01", "<svrl:failed-assert ", "<rep:message ", "<rep:noScenarioMatched>", "</rep:message>",
                               "<detection ", "</detection>", "<report>", '<creator name="apply-rules"/>', '<creator name="compute-conformance"/>']) + t[s:]
    return t


def bloecke_mischen(r, t):
    n = max(1, len(t) // r.randint(2, 12))
    teile = [t[i:i + n] for i in range(0, len(t), n)]
    r.shuffle(teile)
    return "".join(teile)


def html_einbauen(r, t):
    def um(m):
        x = r.choice(HTML)
        name, code, stufe = (("rep:message", "code", "level") if kosit(t) else ("detection", "code", "severity") if cvr(t)
                             else ("svrl:failed-assert", "id", "flag"))
        return m.group(0) if r.random() < .5 else r.choice([
            f"<{name} {code}=\"" + x.replace('"', "&quot;") + f'" {stufe}="fatal">',
            f"<{name} {code}='" + x.replace("'", "") + f"' {stufe}='" + x.replace("'", "") + "'>"])
    return meldungstext(re.sub(r"<(?:svrl:failed-assert|rep:message|detection)\b[^>]*>", um, t), lambda y: r.choice(HTML) + y)


def textsalat(r, t):
    codes = re.findall(r'(?:id|code)="([^"]+)"', t) + ["BR-DE-99", "DE-R-001", "BR-1", "BR-DE-15x", "br-de-15", "BR–DE–15", "CII-SR-9999", "UBL-CR-00001", "BR-DE-15-1"]
    return "".join(r.choice(codes) + r.choice([" ", ",", ";", "\n", "\t", "", "-", "_", ".", ":", "]", "[", "ä", "€", "\u00a0", "-Fehler ", "/", "|", "\0", "(", ")"]) for _ in range(r.randint(1, 400)))


def rauschen(r, t):
    return r.randbytes(r.randint(0, 5000))


KAPUTT = {f.__name__.replace("_", "-"): f for f in (abschneiden, mitte_entfernen, nullblock, bytes_kippen, zeichen_einstreuen, bloecke_mischen, html_einbauen, textsalat, rauschen)}


def ohne_namen(ergebnis):
    """Für loeschen-text: Bei Aufbaufehlern stehen die Namen und beim Validator 2.0 auch die Regel im Text."""
    return {**ergebnis, "messages": [m if m["status"] != "schema" else m["code"] for i, m in enumerate(ergebnis["messages"])
                                     if m["code"] not in [x["code"] for x in ergebnis["messages"][:i]]]}


def uebersetzen(dateien):
    liste = "\n".join(dateien).encode()
    aus = []
    for befehl in (["node", "vergleich.js"], ["php", "vergleich.php"]):
        start = time.time()
        p = subprocess.run(befehl, input=liste, capture_output=True, cwd=os.path.join(PAKET, "tests"))
        if p.returncode:
            sys.exit(f"ABBRUCH {befehl}: {(p.stderr or p.stdout).decode(errors='replace')[-1500:]}")
        aus.append([z for z in p.stdout.split(b"\n") if z])
        if time.time() - start > 300:
            print("auffällig langsam:", befehl, round(time.time() - start), "s")
    ungleich = [d for d, a, b in zip(dateien, *aus) if a != b]
    if not len(aus[0]) == len(aus[1]) == len(dateien):
        sys.exit("ABBRUCH: Zeilen fehlen")
    return {d: json.loads(z)[1] for d, z in zip(dateien, aus[0])}, ungleich


def main():
    quelle, saat, anzahl, ziel = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), os.path.abspath(sys.argv[4])
    r = random.Random(saat)
    alle = sorted(os.path.abspath(os.path.join(o, d)) for o, _, ds in os.walk(quelle) for d in ds)
    os.makedirs(ziel, exist_ok=True)
    auftraege = []  # (art, original, datei)
    for i in range(anzahl):
        q = r.choice(alle)
        with open(q, encoding="utf-8") as f:
            t = f.read()
        art = r.choice(sorted(GLEICH) * 2 + sorted(KAPUTT) * 3)
        neu = (GLEICH.get(art) or KAPUTT[art])(r, t)
        datei = os.path.join(ziel, f"{saat}-{i:05}-{art}")
        with open(datei, "wb") as f:
            f.write(neu if isinstance(neu, bytes) else neu.encode("utf-8", "surrogatepass"))
        auftraege.append((art, q, datei))
    originale = sorted({q for _, q, _ in auftraege})
    ergebnis, ungleich = uebersetzen(originale + [d for _, _, d in auftraege])
    with open(os.path.join(PAKET, "daten", "fehlercodes.json"), encoding="utf-8") as f:
        texte = f.read()
    fehler, zahl = [("ungleich", d) for d in ungleich], {}
    for art, q, d in auftraege:
        zahl[art] = zahl.get(art, 0) + 1
        e = ergebnis[d]
        gleich = ohne_namen(e) == ohne_namen(ergebnis[q]) if art == "loeschen-text" else e == ergebnis[q]
        if art in GLEICH and not gleich:
            fehler.append((art, d))
        if art in ("abschneiden", "nullblock") and e["format"] == "svrl":
            fehler.append((art, d))
        if art == "mitte-entfernen" and e["format"] == "svrl":
            codes = {m["code"]: m["level"] for m in e["messages"]}
            if any(codes.get(m["code"]) != m["level"] for m in ergebnis[q]["messages"]) and not gueltiges_xml(d):
                fehler.append((art, d))
        for m in e["messages"] + ([e["reason"]] if e["reason"] else []):
            schema = m["status"] == "schema"
            erlaubt = re.fullmatch(r"([A-Za-z][A-Za-z0-9._-]{0,99})?", m["code"])
            if schema and not re.fullmatch(r"cvc-[A-Za-z0-9._-]{1,96}|schema-violation|not-wellformed|no-scenario-matched", m["original"]):
                erlaubt = False
            eigenes = [BETROFFEN.sub("", m["missing"]) if schema else m["missing"], *m["fix"], *([m["original"]] if m["original"] and not schema else [])]
            fremd = [x for x in eigenes if json.dumps(x, ensure_ascii=False) not in texte]
            if not erlaubt or fremd:
                fehler.append(("fremder Inhalt", d))
    print(f"Startzahl {saat}: {anzahl} neue Eingaben {dict(sorted(zahl.items()))}")
    print(f"JavaScript und PHP ungleich: {len(ungleich)}, Fehler insgesamt: {len(fehler)}")
    for art, d in fehler[:10]:
        print("  prüfen:", art, d)
    sys.exit(1 if fehler else 0)


main()
