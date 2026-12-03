"""Christmas debugging challenge and its trusted reference solution."""

REFERENCE_CODE = '''GESCHENKE = [
    {"kind": "Mia", "geschenk": "Puppe"},
    {"kind": "Noah", "geschenk": "Bauklötze"},
    {"kind": "Mia", "geschenk": "Buch"},
    {"kind": "Emma", "geschenk": "Ball"},
]

RENNTIERE = [
    "Dasher", "Dancer", "Prancer", "Vixen",
    "Comet", "Cupid", "Donner", "Blitzen",
]


def sortiere_geschenke(geschenke):
    return sorted(geschenke, key=lambda eintrag: eintrag["kind"])


def anzahl_geschenke(geschenke):
    return len(geschenke)


def geschenke_fuer(geschenke, kind):
    return [eintrag for eintrag in geschenke if eintrag["kind"] == kind]


def rentier_liste():
    return RENNTIERE[:]


def flugroute(staedte):
    return ["Nordpol"] + staedte


def nachricht(kind):
    return f"Frohe Weihnachten, {kind}!"


def main():
    staedte = ["Berlin", "Wien", "Rom"]
    mias_geschenke = geschenke_fuer(GESCHENKE, "Mia")
    print("Geschenke:", anzahl_geschenke(GESCHENKE))
    print("Sortiert:", ", ".join(
        eintrag["kind"] for eintrag in sortiere_geschenke(GESCHENKE)
    ))
    print("Für Mia:", ", ".join(
        eintrag["geschenk"] for eintrag in mias_geschenke
    ))
    print("Rentiere:", ", ".join(rentier_liste()))
    print("Route:", " -> ".join(flugroute(staedte)))
    print(nachricht("Kinder"))


if __name__ == "__main__":
    main()
'''

CHECKS = [
    (
        "sortiere_geschenke",
        "Geschenke alphabetisch sortieren",
        'Fehler: Der Sortierschlüssel fragt "kinder" ab. Dieses Feld existiert '
        'nicht; der Name des Kindes steht im Feld "kind".',
    ),
    (
        "anzahl_geschenke",
        "Geschenke richtig zählen",
        'Fehler: len() verwendet den Namen "Geschenk", den es in der Funktion '
        'nicht gibt. Der Parameter für die Liste heißt "geschenke".',
    ),
    (
        "geschenke_fuer",
        "Geschenke für Mia finden",
        'Syntaxfehler: In der Bedingung nach "if" steht eine Zuweisung (=). '
        "Hier muss geprüft werden, ob die beiden Namen gleich sind.",
    ),
    (
        "rentier_liste",
        "Alle acht Rentiere anzeigen",
        "Fehler: rentier_liste gibt nur ein einzelnes Rentier zurück. Die "
        "Aufgabe erwartet die vollständige Liste.",
    ),
    (
        "flugroute",
        "Alle Städte in die Flugroute aufnehmen",
        "Fehler: In der Flugroute wird eine Liste mit einem einzelnen Text "
        "verbunden. Verwende die übergebene Liste staedte.",
    ),
    (
        "nachricht",
        "Namen in die Weihnachtsnachricht einsetzen",
        'Fehler: Die Nachricht ist ein normaler Text. Darum wird "{kind}" '
        "nicht durch den Namen ersetzt. Prüfe den String-Anfang.",
    ),
]

HINT_STAGES = {
    "sortiere_geschenke": [
        "Prüfe, welche Felder die Einträge in GESCHENKE tatsächlich haben.",
        'Der Name des Kindes steht im Feld "kind"; "kinder" ist kein Feld.',
        'Im Sortierschlüssel muss eintrag["kind"] stehen.',
    ],
    "anzahl_geschenke": [
        "Vergleiche den Namen in len(...) mit dem Parameter der Funktion.",
        "Python unterscheidet Groß- und Kleinschreibung; der Parameter heißt geschenke.",
        "Zähle die übergebene Liste: return len(geschenke).",
    ],
    "geschenke_fuer": [
        "In einer if-Bedingung muss geprüft werden, ob zwei Werte gleich sind.",
        "Ein einzelnes = weist zu; für den Vergleich brauchst du ==.",
        'Schreibe: eintrag["kind"] == kind.',
    ],
    "rentier_liste": [
        "Die Funktion soll eine Liste zurückgeben, nicht einen einzelnen Namen.",
        "Der Index [2] wählt nur das dritte Rentier aus.",
        "Gib RENNTIERE ohne Index zurück (oder erstelle eine Kopie davon).",
    ],
    "flugroute": [
        "Die Route soll mit Nordpol beginnen und danach alle Städte enthalten.",
        "Du verbindest gerade eine Liste mit einem Text. staedte ist bereits eine Liste.",
        'Verwende: return ["Nordpol"] + staedte.',
    ],
    "nachricht": [
        "Achte darauf, ob Python den Platzhalter im Text wirklich ersetzt.",
        'Der Text enthält "{kind}", ist aber kein f-String.',
        'Beginne den String mit f: return f"Frohe Weihnachten, {kind}!".',
    ],
}

_BUG_PATCHES = [
    ('key=lambda eintrag: eintrag["kind"]',
     'key=lambda eintrag: eintrag["kinder"]'),
    ("return len(geschenke)", "return len(Geschenk)"),
    ('eintrag["kind"] == kind', 'eintrag["kind"] = kind'),
    ("return RENNTIERE[:]", "return RENNTIERE[2]"),
    ('return ["Nordpol"] + staedte', 'return ["Nordpol"] + "Meran"'),
    ('return f"Frohe Weihnachten, {kind}!"',
     'return "Frohe Weihnachten, {kind}!"'),
]

BUGGY_CODE = REFERENCE_CODE
for _correct, _broken in _BUG_PATCHES:
    if BUGGY_CODE.count(_correct) != 1:
        raise RuntimeError(f"Challenge patch must match once: {_correct}")
    BUGGY_CODE = BUGGY_CODE.replace(_correct, _broken, 1)

EXPECTED_OUTPUT = """Geschenke: 4
Sortiert: Emma, Mia, Mia, Noah
Für Mia: Puppe, Buch
Rentiere: Dasher, Dancer, Prancer, Vixen, Comet, Cupid, Donner, Blitzen
Route: Nordpol -> Berlin -> Wien -> Rom
Frohe Weihnachten, Kinder!"""
