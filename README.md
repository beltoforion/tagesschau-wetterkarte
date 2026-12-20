# Gebietsweise heiter, vereinzelt Weltuntergang?

Begleitarchiv zum Artikel **[„Gebietsweise heiter, vereinzelt Weltuntergang? – Über die Temperaturkarten des Tagesschau-Wetterberichtes“](https://beltoforion.de/de/wetterkarte/index.php)** auf beltoforion.de.

Der Artikel geht dem Vorwurf nach, die Tagesschau färbe ihre Temperaturkarten übertrieben dramatisch ein. Dafür rekonstruiert er die Farbskala der Tagesschau aus 99 Wetterkarten der Jahre 2025 und 2026, verfolgt die Karten der heißesten Tage seit 2003, prüft die Skala auf wahrnehmungsbezogene Gleichmäßigkeit und macht einen Verbesserungsvorschlag, der an echten DWD-Messwerten getestet wird.

Dieses Repository enthält alle Eingabedaten und Python-Skripte, mit denen die Grafiken des Artikels entstanden sind.

---

## Inhalt

- [Ordnerstruktur](#ordnerstruktur)
- [Installation](#installation)
- [Die Skripte und wo sie im Artikel vorkommen](#die-skripte-und-wo-sie-im-artikel-vorkommen)
- [Artikelgrafiken neu erzeugen](#artikelgrafiken-neu-erzeugen)
- [Datenfluss](#datenfluss)
- [Die Skripte im Einzelnen](#die-skripte-im-einzelnen)
- [Daten](#daten)
- [Hinweise und bekannte Eigenheiten](#hinweise-und-bekannte-eigenheiten)

---

## Ordnerstruktur

```
.
├── README.md
├── requirements.txt
├── skripte/                         Python-Skripte (Analyse, Grafiken)
│   └── pfade.py                     zentrale Pfadangaben aller Skripte
├── daten/                           Eingabedaten (versioniert)
│   ├── wetterkarten_2025-2026/      99 Tagesschau-Temperaturkarten (Tag/Nacht)
│   ├── ocr_messwerte/               per OCR gewonnene Temperatur-Farb-Paare
│   ├── jahreshoechstwerte_2003-2026/ Tagesschau-Karten der heißesten Tage je Jahr
│   ├── maximaltemperaturen.txt      Jahreshöchsttemperaturen Deutschland 2003–2026 mit Quellen
│   ├── fremdskalen/                 Farbskalen anderer Anbieter (DWD, t-online, …)
│   ├── andere_karten/               Temperaturkarten anderer Anbieter zum Vergleich
│   └── sonstige/                    Einzelkarten (DWD/Tagesschau April 2025, Juli 2005)
├── ergebnisse/                      von den Skripten erzeugte Grafiken (nicht versioniert)
│   ├── wetterkarten_2025-2026/      Skalenrekonstruktion und -analysen
│   ├── dwd_karten/                  aus DWD-Messwerten gerenderte Karten
│   ├── skalenbeispiele/             Gradienten und Analysen der Fremdskalen
│   └── tagespaare/                  Zwillingstage 2025/2026
└── cache/                           heruntergeladene DWD-Rohdaten (nicht versioniert)
```

`ergebnisse/` und `cache/` werden von den Skripten selbst angelegt und gefüllt. Versioniert sind dort nur `ergebnisse/maximaltemperaturen_diagramm.webp` und der Textbericht `ergebnisse/wetterkarten_2025-2026/scale_full_report.txt`.

---

## Installation

Getestet mit Python 3.12.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Alle Skripte lesen ihre Pfade aus [`skripte/pfade.py`](skripte/pfade.py) und laufen deshalb aus jedem Arbeitsverzeichnis. Die Beispiele in diesem README gehen vom Hauptverzeichnis des Repos aus:

```bash
python skripte/sommerskalen.py
```

Was man wissen sollte:

- **OCR nur bei Bedarf.** `scale.py` liest die Temperaturzahlen per [easyocr](https://github.com/JaidedAI/EasyOCR). Die Ergebnisse liegen bereits in `daten/ocr_messwerte/`; solange diese Dateien vorhanden sind, wird die OCR übersprungen. Wer sie löscht, löst einen kompletten Neulauf aus (easyocr lädt beim ersten Mal seine Modelle herunter, mit CPU dauert das einige Minuten).
- **DWD-Daten werden heruntergeladen.** Die Skripte, die mit Messwerten arbeiten, holen Stationsdaten vom [Open-Data-Server des DWD](https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/kl/) und legen sie in `cache/` ab. Der erste Lauf braucht dafür eine Internetverbindung und etwas Zeit.

---

## Die Skripte und wo sie im Artikel vorkommen

Die Links führen direkt zum jeweiligen Abschnitt des Artikels.

| Artikelabschnitt | Skript | Grafik im Artikel |
|---|---|---|
| [Was gute Temperaturfarbskalen auszeichnen](https://beltoforion.de/de/wetterkarte/index.php#idKriterien) | Daten: [`daten/fremdskalen/`](daten/fremdskalen) · Vertiefung: [`skalenbeispiele_extraktion.py`](skripte/skalenbeispiele_extraktion.py), [`skalenbeispiele_wahrnehmung.py`](skripte/skalenbeispiele_wahrnehmung.py) | Skalen von Kachelmannwetter, t-online, WetterOnline |
| [Tagesschau-Temperaturkarten von 2003 bis 2026](https://beltoforion.de/de/wetterkarte/index.php#idVergleich) | Daten: [`daten/maximaltemperaturen.txt`](daten/maximaltemperaturen.txt), [`daten/jahreshoechstwerte_2003-2026/`](daten/jahreshoechstwerte_2003-2026) | Diagramm der Jahreshöchstwerte, Karten 2003–2026 |
| [Farblicher Gesamteindruck und die Farbanomalie von 2005](https://beltoforion.de/de/wetterkarte/index.php#idFarbanomalie2005) | [`color_avg.py`](skripte/color_avg.py) · Vorarbeiten: [`hsv.py`](skripte/hsv.py), [`hsv_extract.py`](skripte/hsv_extract.py), [`hsv_trend.py`](skripte/hsv_trend.py) | Mosaik der Medianfarben |
| [Der CIE-1931-Farbraum](https://beltoforion.de/de/wetterkarte/index.php#idFarbr%C3%A4ume) und [Technische Grenzen der Farbdarstellung](https://beltoforion.de/de/wetterkarte/index.php#idTechnischeGrenzen) | [`cie1931.py`](skripte/cie1931.py) | Pixelverteilung der Karten 2003, 2012, 2022 im CIE-1931-Diagramm |
| [Rekonstruktion der Farbskala](https://beltoforion.de/de/wetterkarte/index.php#idRekonstruktion) | [`scale.py`](skripte/scale.py) | Übersichtspanel, rekonstruierte Farbskala |
| [Die Farbskalen im Jahr 2025 und 2026](https://beltoforion.de/de/wetterkarte/index.php#idSkalenverschiebungen) | [`scale.py`](skripte/scale.py) | Farbskalen aller Karten |
| [Wie die Farbskala 2026 geändert wurde](https://beltoforion.de/de/wetterkarte/index.php#idVerschiebung2026) | [`sommerskalen.py`](skripte/sommerskalen.py) | Vergleich der Sommerskalen 2025/2026 |
| [Wahrnehmungsbezogene Gleichmäßigkeit](https://beltoforion.de/de/wetterkarte/index.php#idUniformitaet) | [`sommer_gleichmaessigkeit.py`](skripte/sommer_gleichmaessigkeit.py) · Varianten: [`sommer_uniformitaet.py`](skripte/sommer_uniformitaet.py), [`sommer_wahrnehmung.py`](skripte/sommer_wahrnehmung.py), [`viridis_gleichmaessigkeit.py`](skripte/viridis_gleichmaessigkeit.py) | Skala, kumulativer Farbabstand, Helligkeitsverlauf |
| [Ein Verbesserungsvorschlag](https://beltoforion.de/de/wetterkarte/index.php#idLinearisiert) | [`monotone_skala.py`](skripte/monotone_skala.py) | monotone, wahrnehmungslineare Skala |
| [Skalenvergleich auf echten Messdaten](https://beltoforion.de/de/wetterkarte/index.php#idDwdVergleich) | [`monotone_skala.py`](skripte/monotone_skala.py) mit [`dwd_tempkarte.py`](skripte/dwd_tempkarte.py), [`tagespaare.py`](skripte/tagespaare.py), [`dwd_tagesschau_vergleich.py`](skripte/dwd_tagesschau_vergleich.py) | DWD-Höchstwerte 28.06.2026, Tiefstwerte 11.01.2026 |

Nicht im Artikel abgebildet, aber Teil der Untersuchung:

- [`dwd_linear_vergleich.py`](skripte/dwd_linear_vergleich.py) und [`linearitaet_nachweis.py`](skripte/linearitaet_nachweis.py): ältere Fassung des Verbesserungsvorschlags auf Basis der Skala von 2025 (nur linearisiert, Helligkeit nicht monoton).
- [`tagespaare.py`](skripte/tagespaare.py): sucht „Zwillingstage“ 2025/2026 mit ähnlichem Wetter, um beide Skalenjahrgänge direkt zu vergleichen. Das Modul liefert außerdem den DWD-Datenabruf für [`monotone_skala.py`](skripte/monotone_skala.py).

---

## Artikelgrafiken neu erzeugen

Die Skripte schreiben PNG nach `ergebnisse/`. Für den Artikel wurden die Grafiken nach WebP umgewandelt und teils umbenannt. Die Zuordnung unten ist durch einen Bildvergleich mit den im Artikel eingebundenen Dateien belegt.

| Datei im Artikel | Befehl | Ergebnisdatei |
|---|---|---|
| `mosaic_median.webp` | `python skripte/color_avg.py daten/jahreshoechstwerte_2003-2026 ergebnisse/mosaik` | `ergebnisse/mosaik/mosaic.png` |
| `<datum>_cie1932.webp` | `python skripte/cie1931.py daten/jahreshoechstwerte_2003-2026 ergebnisse/cie1931` | `ergebnisse/cie1931/<datum>_cie1931.png` |
| `tmax-diagramm.webp` | – (Skript nicht im Archiv) | `ergebnisse/maximaltemperaturen_diagramm.webp` (versioniert) |
| `uebersicht_panel.webp` | `python skripte/scale.py` | `ergebnisse/wetterkarten_2025-2026/uebersicht_panel.png` |
| `rekonstruierte_farbskala.webp` | `python skripte/scale.py` | `ergebnisse/wetterkarten_2025-2026/rekonstruierte_farbskala.png` |
| `farbskalen_uebersicht.webp` | `python skripte/scale.py` | `ergebnisse/wetterkarten_2025-2026/farbskalen_uebersicht.png` |
| `sommer_skalenvergleich.webp` | `python skripte/sommerskalen.py` | `ergebnisse/wetterkarten_2025-2026/sommer_skalenvergleich.png` |
| `uniformitaet_analyse.webp` | `python skripte/sommer_gleichmaessigkeit.py --ab 12` | `ergebnisse/wetterkarten_2025-2026/sommer_gleichmaessigkeit_ab12.png` |
| `monotone_skala_vergleich.webp` | `python skripte/monotone_skala.py` | `ergebnisse/wetterkarten_2025-2026/monotone_skala.png` |
| `dwd_2026-06-28_tagesschau_2026.webp` | `python skripte/monotone_skala.py` | `ergebnisse/dwd_karten/dwd_max_2026-06-28_sommerskala2026.png` |
| `dwd_2026-06-28_variante.webp` | `python skripte/monotone_skala.py` | `ergebnisse/dwd_karten/dwd_max_2026-06-28_monoton_linear.png` |
| `dwd_2026-01-11_variante_nacht.webp` | `python skripte/monotone_skala.py` | `ergebnisse/dwd_karten/dwd_min_2026-01-11_monoton_linear.png` |

Die Grafik `farbskalen_uebersicht_2025_2026.webp` aus dem Abschnitt [Die Farbskalen im Jahr 2025 und 2026](https://beltoforion.de/de/wetterkarte/index.php#idSkalenverschiebungen) ist eine Variante von `farbskalen_uebersicht.png`, die mit dem heutigen Stand von `scale.py` nicht mehr entsteht.

---

## Datenfluss

```mermaid
flowchart LR
    K[daten/wetterkarten_2025-2026] -->|OCR| S[scale.py]
    S --> J[daten/ocr_messwerte/*.json]
    J --> SS[sommerskalen.py]
    J --> SG[sommer_gleichmaessigkeit.py]
    SG --> VG[viridis_gleichmaessigkeit.py]
    SG --> MS[monotone_skala.py]
    J --> SB[skalenbeispiele_extraktion.py]
    F[daten/fremdskalen] --> SB
    SB --> SW[skalenbeispiele_wahrnehmung.py]
    DWD[(DWD Open Data)] --> DT[dwd_tempkarte.py]
    DT --> C[cache/]
    C --> TP[tagespaare.py]
    TP --> MS
    J --> DV[dwd_tagesschau_vergleich.py]
    C --> DV
    DV --> DL[dwd_linear_vergleich.py]
    DL --> LN[linearitaet_nachweis.py]
```

Die Skripte bauen aufeinander auf und importieren Funktionen voneinander. Die wichtigsten Bibliotheksmodule sind:

| Modul | stellt bereit |
|---|---|
| `scale.py` | OCR, Laden/Speichern der Messwerte, Farbskala (Median je °C), CIELAB-Glättungsspline, Uniformitätsanalyse (ΔE00, L*), viele Diagrammfunktionen |
| `dwd_tempkarte.py` | DWD-Stationsliste und -Download, Interpolation aufs Gitter, Deutschland-Umriss, Cache |
| `dwd_tagesschau_vergleich.py` | `render()`: Temperaturfeld als Karte mit beliebiger Colormap zeichnen |
| `sommerskalen.py` | Auswahl der Sommerkarten (Juni–August) je Jahrgang |
| `sommer_gleichmaessigkeit.py` | interpolierte Sommerskala, Vergleichsgrafik |
| `skalenbeispiele_extraktion.py` | Umparametrisierung auf konstante ΔE00-Rate, Glättung des Helligkeitsverlaufs |
| `tagespaare.py` | DWD-Massendownload (ein ZIP je Station für den ganzen Zeitraum) |
| `skalenvarianten.py` | Bandpalette der Skala und Temperatur-Offset je Karte |
| `pfade.py` | alle Pfade des Archivs |

---

## Die Skripte im Einzelnen

Jedes Skript beschreibt sich im Docstring am Dateianfang ausführlich; `python skripte/<name>.py --help` zeigt die Optionen. Hier der Überblick.

### Jahreskarten 2003–2026

**[`color_avg.py`](skripte/color_avg.py)**: Bestimmt für jedes Bild eines Ordners die Median- oder Mittelwertfarbe (schwarze Ränder ignoriert) und legt die Farben als beschriftetes Kachelraster ab. Daran fällt die grün-orange Karte von 2005 sofort auf.
`python skripte/color_avg.py <eingabeordner> <ausgabeordner> [--stat median|mean]`

**[`cie1931.py`](skripte/cie1931.py)**: Trägt die Pixel jedes Bildes als Punktwolke in die CIE-1931-Normfarbtafel ein, zusammen mit den Farbumfängen von PAL/EBU, Rec. 709, Röhrenmonitor und Display P3.
`python skripte/cie1931.py <eingabeordner> <ausgabeordner>`

**[`hsv.py`](skripte/hsv.py)**: Panel aus Originalkarte und ihren drei HSV-Kanälen (Farbton, Sättigung, Helligkeit) als Graustufen, 1920×1080.
`python skripte/hsv.py <bild> [-o ausgabe.png]`

**[`hsv_extract.py`](skripte/hsv_extract.py)**: Zerlegt ein Bild in H-, S-, V-Graustufenbilder (`split`) oder setzt sie wieder zusammen (`compose`).

**[`hsv_trend.py`](skripte/hsv_trend.py)**: Zeitreihe von Farbton und Sättigung der Jahreskarten unter der jeweiligen Jahreshöchsttemperatur.
`python skripte/hsv_trend.py means_hsv.csv daten/maximaltemperaturen.txt out.png`
Die Eingabedatei `means_hsv.csv` (Mittelwerte H, S, V je Karte) ist nicht im Archiv, und das Skript, das sie erzeugt hat, auch nicht.

### Rekonstruktion der Tagesschau-Skala

**[`scale.py`](skripte/scale.py)**: Kernstück des Archivs. Erkennt per OCR die Temperaturzahlen auf den 99 Karten in `daten/wetterkarten_2025-2026/`, tastet die Kartenfarbe direkt neben jeder Zahl ab und sammelt so 937 Temperatur-Farb-Paare. Daraus berechnet es die Farbskala (Median je °C), legt einen robusten Glättungsspline im CIELAB-Raum hindurch und erzeugt die Diagramme: CIE-1931-Verteilung, 3D-RGB-Kurve, Farbskalen aller Karten, Uniformitätsanalyse sowie ein Drei-Panel-Bild je Karte (`<karte>_panel.png`), beim OCR-Lauf zusätzlich Kontrollbilder (`<karte>_ocr.*`, `<karte>_cie.*`). Ohne Argumente aufrufen.

**[`skalenvarianten.py`](skripte/skalenvarianten.py)**: Hilfsmodul. Clustert alle Messfarben zur festen Bandpalette der Skala und schätzt je Karte, um wie viel Grad die Skala verschoben ist. Damit lassen sich Karten mit derselben Skalenvariante finden.

### Sommerskalen 2025 und 2026

Diese Skripte verwenden nur Karten aus dem meteorologischen Sommer (1. Juni bis 31. August), damit kein saisonaler Skalenwechsel in den Daten steckt.

**[`sommerskalen.py`](skripte/sommerskalen.py)**: Rekonstruiert je Jahrgang die kontinuierliche Sommerskala und bestimmt die Verschiebung zwischen 2025 und 2026: das Δt, bei dem der mittlere Farbabstand ΔE00 zwischen beiden Skalen am kleinsten ist (Ergebnis: etwa 4,8 K). `--nur-tag` beschränkt die Auswertung auf die Tageskarten.

**[`sommer_gleichmaessigkeit.py`](skripte/sommer_gleichmaessigkeit.py)**: Die Gleichmäßigkeitsgrafik des Artikels: die Skala, der kumulative Farbabstand ΔE00 über der Temperatur (bei einer wahrnehmungsgleichmäßigen Skala eine Gerade) und der Helligkeitsverlauf L*. Optionen: `--jahr`, `--ab TEMP`, `--gemessen` (Medianfarben statt Ausgleichskurve).

**[`sommer_uniformitaet.py`](skripte/sommer_uniformitaet.py)**: Lokaler Farbabstand je Kelvin entlang beider Sommerskalen. Spitzen zeigen Bereiche, in denen die Farbe abrupt umschlägt.

**[`sommer_wahrnehmung.py`](skripte/sommer_wahrnehmung.py)**: Ausführliche Uniformitätsanalyse je Jahrgang (Farbgradient mit Bootstrap-Fehlerbalken, Bogenlänge, L*, Vergleich ΔE76/ΔE00/CAM16-UCS). `--geglaettet` wertet die Ausgleichskurve statt der Messpunkte aus.

**[`viridis_gleichmaessigkeit.py`](skripte/viridis_gleichmaessigkeit.py)**: Dieselbe Darstellung wie `sommer_gleichmaessigkeit.py`, mit einer Skala der Viridis-Familie (Standard: Magma) als Referenz. `--skala`, `--ab`.

### Verbesserungsvorschlag

**[`monotone_skala.py`](skripte/monotone_skala.py)**: Baut aus der Sommerskala 2026 eine Variante mit denselben Farbtönen, aber monoton fallender Helligkeit und konstantem Farbabstand je Kelvin, gestreckt auf −20 bis 42 °C. Erzeugt die Auswertung der neuen Skala und die DWD-Vergleichskarten des Artikels (Sommerskala 2026, neue Variante, Magma). Optionen: Datum der Tageskarte (Standard 2026-06-28), `--nacht` (Standard 2026-01-11), `--ab`.

**[`dwd_linear_vergleich.py`](skripte/dwd_linear_vergleich.py)**: Ältere Variante: DWD-Karte eines Tages in der rekonstruierten Skala von 2025 und in einer nur wahrnehmungslinear umparametrisierten Fassung.
`python skripte/dwd_linear_vergleich.py 2025-04-17 --anchor tag-2025-04-16.webp`

**[`linearitaet_nachweis.py`](skripte/linearitaet_nachweis.py)**: Belegt für diese ältere Variante, dass jeder Kelvin-Schritt denselben Farbabstand trägt.

### DWD-Messwerte

**[`dwd_tempkarte.py`](skripte/dwd_tempkarte.py)**: Lädt die Tageswerte (Mittel, Maximum oder Minimum) aller DWD-Klimastationen für ein Datum, interpoliert sie auf ein Gitter und zeichnet eine Deutschlandkarte mit beliebiger matplotlib-Colormap.
`python skripte/dwd_tempkarte.py 2025-07-02 --param max --cmap RdYlBu_r`

**[`dwd_tagesschau_vergleich.py`](skripte/dwd_tagesschau_vergleich.py)**: Rendert eine DWD-Karte in der rekonstruierten Tagesschau-Skala derjenigen Skalenvariante, die ein Ankerbild verwendet. Die Funktion `render()` zeichnet auch die Karten von `monotone_skala.py` und `tagespaare.py`.
`python skripte/dwd_tagesschau_vergleich.py 2025-07-01 --anchor tag-2025-07-04.webp`

**[`tagespaare.py`](skripte/tagespaare.py)**: Sucht Tagespaare aus 2025 und 2026 mit möglichst ähnlichem Temperaturfeld (mittleres pixelweises ΔE00 in der Tagesschau-Basisskala) und rendert sie nebeneinander. Lädt dafür die DWD-Daten 01.01.2025–31.07.2026 einmalig in `cache/kl_bulk_*.json`. Der Paarvergleich braucht rund 12 Minuten. `--no-render` gibt nur die Paarliste aus.

### Skalen anderer Anbieter

**[`skalenbeispiele_extraktion.py`](skripte/skalenbeispiele_extraktion.py)**: Schneidet die Farbskalen aus den Kartenausschnitten in `daten/fremdskalen/` (Kachelmannwetter, DWD, t-online, WetterOnline) und tastet sie einheitlich über 2–38 °C als Gradientenbild ab. Dazu kommen Referenzskalen (viridis, plasma, inferno, magma, cividis) und mehrere Varianten der Tagesschau-Skala.

**[`skalenbeispiele_wahrnehmung.py`](skripte/skalenbeispiele_wahrnehmung.py)**: Uniformitätsanalyse aller dieser Gradienten. Setzt einen Lauf von `skalenbeispiele_extraktion.py` voraus.

---

## Daten

### `daten/wetterkarten_2025-2026/`

99 Temperaturkarten aus dem Tagesschau-Wetterbericht, 1920×1080, Januar 2025 bis August 2026. Grundlage der Skalenrekonstruktion.

- `tag-JJJJ-MM-TT.webp`: Tageshöchstwerte
- `nacht-JJJJ-MM-TT.webp`: Tiefstwerte der Nacht

Die Bilder liegen verlustfrei als WebP vor, pixelgleich zu den ursprünglichen PNG-Aufnahmen.

### `daten/ocr_messwerte/`

Ergebnis der OCR aus `scale.py`; die meisten anderen Skripte lesen nur diese Dateien.

- `per_file_rgb_map.json`: je Karte: Temperatur → Liste der gemessenen RGB-Farben
- `aggregated_rgb_map.json`: dasselbe über alle Karten zusammengefasst

### `daten/jahreshoechstwerte_2003-2026/`

Tagesschau-Temperaturkarten zum heißesten Tag jedes Jahres von 2003 bis 2026, benannt nach dem Datum der Karte (meist ein Tag vor dem Rekordtag in `maximaltemperaturen.txt`). Für 2006 und 2007 gibt es keine Karten.

### `daten/maximaltemperaturen.txt`

Höchste in Deutschland gemessene Temperatur jedes Jahres 2003–2026 mit Datum und Quelle (überwiegend DWD-Berichte). Das zugehörige Diagramm des Artikels liegt als `ergebnisse/maximaltemperaturen_diagramm.webp` bei; das Skript dazu ist nicht im Archiv.

### `daten/fremdskalen/`

Kartenausschnitte mit den Farbskalen anderer Anbieter, Eingabe für `skalenbeispiele_extraktion.py`:
`scale_kachelmannwetter.webp` (Modellkarte DEU-HD), `scale_dwd.webp`, `scale_t-online.webp`, `scale_wetter-online.webp`.

### `daten/andere_karten/`

Temperaturkarten anderer Anbieter aus dem Mai und Juni 2026 zum Vergleich: Kachelmannwetter (Modellkarten DEU-HD), t-online (eigene Karten und Meteociel), WetterOnline sowie zwei Bildschirmfotos von wxcharts.com. Ursprünglich als komplette Webseiten gespeichert, hier auf die Kartenbilder reduziert.

### `daten/sonstige/`

Einzelkarten: Tagesschau-Karte vom 16.04.2025, DWD-Karte vom 17.04.2025 und die Karte vom 17.07.2005.

### Herkunft und Rechte

Die Wetterkarten stammen aus den Sendungen und Webseiten der jeweiligen Anbieter (ARD/Tagesschau, DWD, Kachelmannwetter, t-online, WetterOnline, wxcharts); die Rechte daran liegen bei ihnen. Sie sind hier als Belegmaterial zum Artikel archiviert. Die DWD-Messwerte stammen vom [Climate Data Center des DWD](https://opendata.dwd.de/climate_environment/CDC/), der Deutschland-Umriss aus [isellsoap/deutschlandGeoJSON](https://github.com/isellsoap/deutschlandGeoJSON).

---

## Hinweise und bekannte Eigenheiten

- **`nacht-2026-02-01-2016.webp`** trägt einen Zusatz im Dateinamen und wird deshalb von den Sommer-Skripten als „kein Datum im Namen“ übersprungen. In `scale.py` fließt die Karte normal ein.
- **OCR-Fehlmessung:** In `nacht-2026-07-24.webp` erkennt die OCR eine „4“ im Kartengelände, wo kein Temperaturwert steht. `sommer_gleichmaessigkeit.py` und die darauf aufbauenden Skripte schließen diesen Messpunkt aus (`FEHLMESSUNGEN`).
- **Dateiformat:** Die Skripte schreiben PNG. Welche Ergebnisdatei im Artikel unter welchem Namen erscheint, steht in [Artikelgrafiken neu erzeugen](#artikelgrafiken-neu-erzeugen).
- **OCR-Kontrollbilder** (`<karte>_ocr.*`, `<karte>_cie.*`) entstehen nur, wenn `scale.py` die OCR tatsächlich ausführt, also wenn `daten/ocr_messwerte/` fehlt. Sie tragen die Endung der Eingabekarte, heute also `.webp`.
