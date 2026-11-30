"""Short geography quiz for the North Pole climate mission."""

GEOGRAPHY_TASKS = [
    {
        "id": "g1",
        "prompt": "Kartenrätsel: Auf einer Karte im Maßstab 1 : 25 000 000 ist die geplante Rentierroute 2,4 cm lang. Wie weit ist sie in Wirklichkeit?",
        "options": [
            {"id": "a", "text": "60 km"},
            {"id": "b", "text": "600 km"},
            {"id": "c", "text": "6 000 km"},
            {"id": "d", "text": "24 km"},
        ],
        "answer": "b",
    },
    {
        "id": "g2",
        "prompt": "Byte hat die Polarkarte verkehrt herum gehalten. Wo liegt der geografische Nordpol?",
        "options": [
            {"id": "a", "text": "Auf dem Festland Grönlands"},
            {"id": "b", "text": "Auf dem Kontinent Antarktika"},
            {"id": "c", "text": "Im Arktischen Ozean, auf dem Meereis"},
            {"id": "d", "text": "In der Mitte Sibiriens"},
        ],
        "answer": "c",
    },
    {
        "id": "g3",
        "prompt": "Das helle Meereis schmilzt und dunkles Meer wird sichtbar. Warum kann sich die Arktis dadurch zusätzlich erwärmen?",
        "options": [
            {"id": "a", "text": "Dunkles Wasser nimmt mehr Sonnenenergie auf als helles Eis."},
            {"id": "b", "text": "Dunkles Wasser reflektiert mehr Sonnenlicht als helles Eis."},
            {"id": "c", "text": "Das Schmelzen schaltet die Sonne im Sommer länger ein."},
            {"id": "d", "text": "Meerwasser wird beim Schmelzen dauerhaft wärmer als Luft."},
        ],
        "answer": "a",
    },
    {
        "id": "g4",
        "prompt": "Die Rentiere fragen, ob schmelzendes Eis den Meeresspiegel steigen lässt. Welche Antwort stimmt?",
        "options": [
            {"id": "a", "text": "Schmelzendes schwimmendes Meereis lässt den Meeresspiegel stark steigen."},
            {"id": "b", "text": "Kein Eis kann den Meeresspiegel beeinflussen."},
            {"id": "c", "text": "Nur Schnee auf dem Meereis lässt den Meeresspiegel steigen."},
            {"id": "d", "text": "Schmelzendes Landeis, etwa auf Grönland, trägt zum Meeresspiegelanstieg bei."},
        ],
        "answer": "d",
    },
    {
        "id": "g5",
        "prompt": "Auf der Wetterstation steht: „Heute schneit es am Nordpol nicht.“ Was braucht der Weihnachtsmann, um zu beurteilen, ob sich das Klima verändert?",
        "options": [
            {"id": "a", "text": "Nur die Temperatur von heute Morgen"},
            {"id": "b", "text": "Die Wettervorhersage für morgen"},
            {"id": "c", "text": "Langjährige Wetterdaten und Trends über Jahrzehnte"},
            {"id": "d", "text": "Die Schneehöhe an einem einzigen Messpunkt"},
        ],
        "answer": "c",
    },
]
