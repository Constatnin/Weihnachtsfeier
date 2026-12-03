# Operation Weihnachtsmann

Ein lokales Weihnachts-Spiel für zwei Lehrkräfte: Beide treten an eigenen Computern in einem Fach gegeneinander an. Eine Leinwand zeigt Aufgaben und Live-Fortschritt. Zur Laufzeit werden weder Internet noch Datenbank benötigt.

## Voraussetzungen

Python 3.10 oder neuer. Die Installation der benötigten Pakete kann Internetzugang erfordern; danach läuft das Spiel lokal im Schulnetz.

## Installation und Start

Öffne ein Terminal im Projektordner.

### Windows (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python weihnachtsfeier.py
```

### macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python weihnachtsfeier.py
```

### Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python weihnachtsfeier.py
```

Falls `venv` unter Linux fehlt, installiere das Python-venv-Paket deiner Distribution (unter Ubuntu/Debian: `sudo apt install python3-venv`).

## Spiel starten

Auf dem Server-Computer `http://127.0.0.1:8000` öffnen, ein Fach wählen und das Leinwand-Spiel einrichten. Die Lehrkräfte öffnen die angezeigte Netzwerkadresse auf ihren eigenen Geräten und treten mit dem Raumcode bei. Alle Geräte müssen im selben WLAN/Schulnetz sein; erlaube den Zugriff auf Port **8000** gegebenenfalls in der Firewall. Mit **Strg+C** beendest du den Server.

Veröffentliche den Server nicht im Internet; verwende ihn nur in einem vertrauenswürdigen lokalen Netzwerk.

## Fächer

- **Informatik:** Sechs Fehler im Weihnachtsprogramm finden.
- **Mathematik:** Vier Aufgaben auf Papier lösen und Ergebnisse eintragen.
- **Geografie:** Fünf Fragen in der „Polarmission: Schnee retten“.
- **Geschichte:** Fünf Fragen in der „Zeitreise durch die Weihnachtsgeschichte“.

In allen Fächern gewinnt, wer zuerst alle Aufgaben richtig löst. Die Lösungen werden nicht an die Browser übertragen.

Im Informatikspiel wird nur der Syntaxfehler sofort markiert. Bei einer Minute ohne Fortschritt erscheint jeweils die nächste, konkretere Tippstufe. Jeder neu gelöste Teil setzt den Tipp-Timer zurück.
