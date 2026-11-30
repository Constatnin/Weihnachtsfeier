GESCHENKE = [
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
    return RENNTIERE


def flugroute(staedte):
    return ["Nordpol"] + staedte


def nachricht(kind):
    return "Frohe Weihnachten, "+kind+"!"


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
