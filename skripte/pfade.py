"""Zentrale Pfade des Archivs.

Alle Skripte beziehen ihre Ein- und Ausgabeorte von hier. Die Pfade sind
am Repo-Wurzelverzeichnis verankert, die Skripte laufen deshalb aus jedem
Arbeitsverzeichnis heraus (z. B. ``python skripte/scale.py`` im Repo oder
``python scale.py`` in skripte/).

Aufbau:
    daten/       Eingabedaten (versioniert)
    ergebnisse/  von den Skripten erzeugte Grafiken (nicht versioniert)
    cache/       heruntergeladene DWD-Rohdaten (nicht versioniert)
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# --- Eingabedaten ----------------------------------------------------------
DATEN = ROOT / "daten"
# Tagesschau-Temperaturkarten 2025/2026 (Tag- und Nachtkarten, 1920x1080)
WETTERKARTEN = DATEN / "wetterkarten_2025-2026"
# Ausschnitte mit den Farbskalen anderer Anbieter (DWD, t-online, ...)
FREMDSKALEN = DATEN / "fremdskalen"
# OCR-Messwerte aus scale.py: Temperatur -> gemessene Kartenfarben
OCR_MESSWERTE = DATEN / "ocr_messwerte"
AGGREGATED_JSON = OCR_MESSWERTE / "aggregated_rgb_map.json"
PER_FILE_JSON = OCR_MESSWERTE / "per_file_rgb_map.json"

# --- Ergebnisse ------------------------------------------------------------
ERGEBNISSE = ROOT / "ergebnisse"
# Auswertungen der Tagesschau-Karten (scale.py, sommer*.py, ...)
ERGEBNISSE_KARTEN = ERGEBNISSE / "wetterkarten_2025-2026"
# aus DWD-Messwerten gerenderte Temperaturkarten
DWD_KARTEN = ERGEBNISSE / "dwd_karten"
# Gradientenbilder und Analysen der Fremdskalen
SKALENBEISPIELE = ERGEBNISSE / "skalenbeispiele"
# Zwillingstage 2025/2026 (tagespaare.py)
TAGESPAARE = ERGEBNISSE / "tagespaare"

# --- Cache -----------------------------------------------------------------
# DWD-Stationsdaten und Deutschland-Umriss, wird bei Bedarf neu geladen
CACHE = ROOT / "cache"
