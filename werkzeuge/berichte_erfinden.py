"""Erfindet wohlgeformte Prüfberichte nach einer Grammatik und vergleicht das Ergebnis mit einem XML-Parser.

Aufruf: python3 -I werkzeuge/berichte_erfinden.py <startzahl> <anzahl> <zielordner>
Gleiche Startzahl = gleiche Berichte. Anders als zufallseingaben.py geht das Programm nicht
von echten Berichten aus. Es baut SVRL- und KoSIT-Berichte (1.x und 2.0) aus allem, was XML erlaubt:
fremde Präfixe, Kommentare, CDATA und DOCTYPE mit Codes darin, einfache und doppelte
Anführungszeichen, Leerraum an jeder erlaubten Stelle. Danach läuft vergleichen.py.
"""
import json
import os
import random
import subprocess
import sys

PAKET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVRL = "http://purl.oclc.org/dsdl/svrl"
KOSIT = "http://www.xoev.de/de/validator/varl/1"
SZENARIO = "http://www.xoev.de/de/validator/framework/1/scenarios"
XVRL = "http://www.xproc.org/ns/xvrl"  # KoSIT-Validator 2.0
SCHRITTE = ["detect-scenarios", "select-scenario", "retrieve-artifacts", "prepare-rules", "apply-rules", "decision-recommendation"]
STUFEN = ["fatal", "error", "warning", "information", "info", "FATAL", "", "x"]
ANDERE = ["active-pattern", "fired-rule", "metadata", "text", "diagnostic-reference", "failed-assertion", "messages", "report"]

startzahl, anzahl, ziel = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
zufall = random.Random(startzahl)
with open(os.path.join(PAKET, "daten", "fehlercodes.json"), encoding="utf-8") as f:
    codes = json.load(f)["codes"]
SCHEMA = [c for c, x in codes.items() if x["status"] == "schema"]
CODES = [c for c in codes if c not in SCHEMA]
CVC = [c for c in SCHEMA if c.startswith("cvc-")] + ["cvc-neu.7"]


def oft(chance):
    return zufall.random() < chance


def mehrere(baustein, hoechstens):
    return "".join(baustein() for _ in range(zufall.randint(0, hoechstens)))


def leerraum():
    return mehrere(lambda: zufall.choice(" \n\t"), 3)


def falle():
    """Text, der wie eine Meldung oder wie Markup aussieht, aber keines ist."""
    code = zufall.choice(CODES)
    return zufall.choice([f'<svrl:failed-assert id="{code}" flag="fatal"/>', f'<rep:message code="{code}"/>', f'id="{code}"', f"[{code}]",
                          "it's", '"', ">", "a > b", "</x>", "<x", "<?p?>", "<![CDATA["])


def schema_text():
    """Text einer Schema-Meldung wie von Java, mit Fallen in den Werten"""
    a, b, c = (zufall.choice(["", "cbc:", "x-1:"]) + zufall.choice(["ID", "Größe", "_a.b-c", "A" * zufall.choice([1, 100, 101])]) for _ in range(3))
    wert = zufall.choice(["x", "28.12.2026", "", f"element '{b}'", "a > b", "&amp;", "&lt;b&gt;", f"attribute '{c}'"])
    return zufall.choice(["", " ", "\n  "]) + zufall.choice([
        f"Attribute '{c}' must appear on element '{a}'.", f"Element '{a}' must have no element [children], and the value must be valid.",
        f"Invalid content was found starting with element '{{\"urn:x\":{b}}}'. One of '{{\"urn:x\":{a}, \"urn:x\":{c}}}' is expected.",
        f"Content des Elements '{a}' ist nicht vollständig. '{{{b}}}' wird erwartet.", f"'{wert}' is not a valid value for 'date'.",
        f"The value '{wert}' of attribute '{c}' on element '{a}' is not valid with respect to its type, 'date'."])


def attribut(name, wert):
    zeichen = zufall.choice("\"'")
    wert = wert.replace("&", "&amp;").replace("<", "&lt;").replace(zeichen, "&quot;" if zeichen == '"' else "&apos;")
    return f" {leerraum()}{name}{leerraum()}={leerraum()}{zeichen}{wert}{zeichen}"


def inhalt():
    return zufall.choice([
        lambda: "<!--" + mehrere(falle, 3).replace("--", "- -") + " -->",
        lambda: "<?pi " + falle().replace("?>", "? >") + " ?>",
        lambda: "<![CDATA[" + mehrere(falle, 3).replace("]]>", "]] >") + "]]>",
        lambda: zufall.choice(["Text", "ä ö ü €", "\U0001F6A8", "&amp;", "&lt;", "&#x3c;", "'", '"', ">", "\r\n"]),
        leerraum,
    ])()


def element(praefix, name, attribute, innen):
    kopf = f"<{praefix}{name}" + "".join(attribut(*a) for a in attribute) + leerraum()
    if innen is None:
        return kopf + "/>"
    return f"{kopf}>{innen}</{praefix}{name}{leerraum()}>"


def meldung(praefix, name, kennung, stufe, codes=CODES):
    schema = oft(0.2)  # Aufbaufehler, manche nennen die verletzte Regel erst im Text oder im Prüfschritt
    code = zufall.choice(CVC + ["schema-violation", "not-wellformed", "generic-error"]) if schema else zufall.choice(codes)
    regel = zufall.choice(CVC) + ": " if code == "schema-violation" and oft(0.7) else ""
    if code.startswith("cvc-") and oft(0.1):
        code += " "
    attribute = [(kennung, code), (stufe, zufall.choice(STUFEN))]
    if oft(0.15):
        attribute.pop()  # ohne Stufe gilt die amtliche
    attribute += [(n, falle()) for n in zufall.sample(["test", "location", "role", "xml:lang", "my-id", "flags", "idref"], zufall.randint(0, 3))]
    zufall.shuffle(attribute)
    if oft(0.2):
        return element(praefix, name, attribute, None)
    if name == "message" and oft(0.8):
        attribute = [("id", zufall.choice(["val-xml.1", "val-xsd.2", "val-sch.1.3"])), *attribute]
    if schema:
        text = regel + schema_text()
        return element(praefix, name, attribute, element(praefix, "message", [], text) + anderes(praefix) if name == "detection" else text)
    text = element(praefix, "text", [], mehrere(inhalt, 3)) if oft(0.8) else ""
    return element(praefix, name, attribute, mehrere(inhalt, 3) + text)


def anderes(praefix, tiefe=0):
    attribute = [(n, falle()) for n in zufall.sample(["id", "name", "context", "code", "level", "document"], zufall.randint(0, 4))]
    if tiefe > 4 or oft(0.4):
        return element(praefix, zufall.choice(ANDERE), attribute, None)
    return element(praefix, zufall.choice(ANDERE), attribute, mehrere(lambda: anderes(praefix, tiefe + 1) if oft(0.5) else inhalt(), 3))


def svrl(praefix):
    def eintrag():
        name = zufall.choice(["failed-assert", "successful-report"])
        return meldung(praefix, name, "id", "flag") if oft(0.4) else anderes(praefix) if oft(0.7) else inhalt()
    return element(praefix, "schematron-output", [xmlns(praefix, SVRL)], mehrere(eintrag, 12))


def kosit(praefix):
    urteil = [("valid", zufall.choice(["true", "false"]))] if oft(0.9) else []
    geprueft = zufall.choice(["scenarioMatched", "noScenarioMatched"])
    codes = zufall.sample(CODES, 12)  # wenige, damit die Einstellungen die Meldungen auch treffen
    rest = codes[:]

    def einstellung():
        treffer = [rest.pop() for _ in range(min(len(rest), zufall.randint(0, 3)))]
        text = "".join(zufall.choice(["{} ", " {}\n", "\t<![CDATA[{}]]> ", "<!-- " + zufall.choice(codes) + " -->{}\r\n"]).format(c) for c in treffer)
        stufe = [("level", zufall.choice(STUFEN))] if oft(0.9) else []
        return element("s:", "customLevel", [xmlns("s:", SZENARIO), *stufe], text or None)

    einstellungen = mehrere(einstellung, 4)
    meldungen = mehrere(lambda: meldung(praefix, "message", "code", "level", codes), 6)
    abbruch = '<div class="processing-errors">x</div>' if oft(0.2) else '<div class="hinweis">x</div>'
    innen = (element(praefix, "engine", [], mehrere(inhalt, 2)) + element(praefix, geprueft, [], einstellungen + meldungen)
             + element(praefix, "assessment", [], abbruch + mehrere(inhalt, 2)))
    return element(praefix, "report", [xmlns(praefix, KOSIT), *urteil], innen)


def cvr(praefix):
    """Bericht des KoSIT-Validators 2.0. In den Schritten davor steckt die ganze Rechnung, hier mit Fallen."""
    def nachbau(name, attribute, tiefe):
        return element(praefix, name, attribute, None if tiefe == 0 or oft(0.3) else mehrere(lambda: nachgemacht(tiefe - 1), 3))

    def nachgemacht(tiefe):
        return zufall.choice([
            lambda: nachbau("creator", [("name", zufall.choice(["apply-rules", "compute-conformance", "parse-document"]))], tiefe),
            lambda: nachbau("detection", [("code", zufall.choice(CODES)), ("severity", "error")], tiefe),
            lambda: nachbau(zufall.choice(["report", "reports", "metadata", "message"]), [], tiefe),
            inhalt,
        ])()

    def schritt(name, befunde):
        wer = element(praefix, "creator", [("name", name), *([("version", falle())] if oft(0.2) else [])], None if oft(0.7) else mehrere(inhalt, 2))
        return element(praefix, "report", [], leerraum() + element(praefix, "metadata", [], mehrere(inhalt, 2) + wer) + befunde + mehrere(inhalt, 2))

    def befund():
        return meldung(praefix, "detection", "code", "severity")

    def fremder_befund():
        if oft(0.2):
            return element(praefix, "detection", [("code", zufall.choice(["no-scenario-matched", "not-wellformed"])), ("severity", "error")], None)
        return element(praefix, "detection", [("severity", "info")] if oft(0.5) else [("code", "scenario-matched"), ("severity", "info")],
                       element(praefix, "message", [], mehrere(lambda: nachgemacht(3), 4)))

    fertig = oft(0.7)
    innen = schritt("parse-document", mehrere(fremder_befund, 2))
    for name in SCHRITTE:
        if oft(0.7):
            innen += schritt(name, mehrere(befund if name == "apply-rules" else fremder_befund, 5))
    if fertig:
        innen += schritt("compute-conformance", mehrere(fremder_befund, 1))
    kopf = [xmlns(praefix, XVRL), ("xmlns:cvr", "urn:conformatron:cvr:draft"), ("cvr:status", "COMPLETED" if fertig else "CANCELLED")]
    zufall.shuffle(kopf)
    return element(praefix, "reports", kopf, element(praefix, "metadata", [], mehrere(inhalt, 2)) + innen)


def xmlns(praefix, namensraum):
    return (f"xmlns:{praefix[:-1]}" if praefix else "xmlns", namensraum)


def doctype():
    zeilen = [f'<!ENTITY e "a > b \' [{zufall.choice(CODES)}] &#60;">', f"<!-- {zufall.choice(CODES)} ' \" ] -->", "<?q ' ?>",
              '<!ATTLIST a b CDATA "]>">', "<!ELEMENT a ANY>", " "]
    return zufall.choice(["", "", "<!DOCTYPE x>", "<!DOCTYPE x [" + "".join(zufall.sample(zeilen, zufall.randint(0, 4))) + "]>"])


os.makedirs(ziel, exist_ok=True)
for i in range(anzahl):
    praefix = zufall.choice(["svrl:", "rep:", "", "S.x-1:", "ü:", "failed-assert:"])
    kopf = zufall.choice(["", '<?xml version="1.0"?>', "<?xml version='1.0' encoding='utf-8' standalone='no'?>\n"])
    bericht = zufall.choice([svrl, kosit, cvr])(praefix)
    with open(os.path.join(ziel, f"{startzahl}-{i:05}.xml"), "w", encoding="utf-8", newline="") as f:
        f.write(kopf + doctype() + leerraum() + bericht + leerraum() + zufall.choice(["", "<!-- Ende ' -->", "<?e?>"]))
sys.exit(subprocess.run([sys.executable, "-I", os.path.join(PAKET, "werkzeuge", "vergleichen.py"), ziel]).returncode)
