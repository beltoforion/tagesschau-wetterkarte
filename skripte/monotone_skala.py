"""Monotone, wahrnehmungslineare Variante der Tagesschau-Sommerskala 2026.

Ausgangspunkt ist die interpolierte Sommerskala 2026 (Ausgleichskurve wie
in sommerskalen.py). Daraus entsteht eine Skala mit denselben Farbtoenen in
derselben Reihenfolge, die zwei Bedingungen erfuellt:

  * Monotone Helligkeit: L* faellt vom kalten zum heissen Ende durchgehend.
    Die Tagesschau-Skala wird bis etwa 20 °C heller und erst danach dunkler.
    Die warme Haelfte (ab dem Helligkeitsmaximum) bleibt deshalb wie sie
    ist; die kalte Haelfte wird aufgehellt, am kalten Ende um DL_KALT
    L*-Einheiten ueber das bisherige Maximum. Farbton (CIELAB-Winkel)
    bleibt erhalten, die Buntheit wird nur so weit reduziert, wie es der
    sRGB-Farbraum bei der neuen Helligkeit verlangt.
  * Wahrnehmungslinearitaet: die Farben werden so ueber die Temperatur
    verteilt, dass jedes Kelvin denselben Farbabstand (CIEDE2000) traegt.

Die neue Skala wird anschliessend ueber den Bereich T_MIN_NEU bis T_MAX_NEU
gelegt (-20 bis 42 °C): eine einzige Skala fuer das ganze Jahr statt einer
Sommerskala. Weil der Farbabstand je Kelvin konstant ist, bleibt sie dabei
wahrnehmungslinear; nur die Rate aendert sich.

Das Skript erzeugt
  1. die Auswertung der neuen Skala (Skala, kumulativer Farbabstand,
     Helligkeit) im Stil von sommer_gleichmaessigkeit.py und
  2. drei ansonsten identische DWD-Messwertkarten eines Tages
     (Tageshoechstwerte): in der Sommerskala 2026, in der neuen Variante
     und in Magma (matplotlib), linear ueber denselben Temperaturbereich,
  3. eine DWD-Messwertkarte der Tagestiefstwerte einer kalten Nacht in der
     neuen Variante (--nacht), gezeigt ist deren kalter Teil bis zur
     Starttemperatur der Tageskarten.

Die Auswertung zeigt die neue Skala ueber ihren ganzen Bereich. Die
Karten zeigen wie die uebrigen Auswertungen den Bereich ab 12 °C (--ab) bis
zum heissen Ende der Sommerskala.

Aufruf (im Repo-Verzeichnis, venv):
    python skripte/monotone_skala.py               # Karten fuer den 28.06.2026
    python skripte/monotone_skala.py 2026-07-31    # anderer Tag
    python skripte/monotone_skala.py --ab 6        # Karten ab 6 °C
    python skripte/monotone_skala.py --nacht 2025-02-18   # andere Nacht
"""

import argparse
import sys
from datetime import date
from pathlib import Path

import colour
import matplotlib
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

import dwd_tempkarte as dwd
import pfade
import tagespaare
from dwd_tagesschau_vergleich import render
from scale import load_per_file_rgb_map, analyze_perceptual_uniformity
from skalenbeispiele_extraktion import (linearize_colors,
                                        smooth_lightness_profile, to_lab)
from sommer_gleichmaessigkeit import (FEHLMESSUNGEN, interpolierte_skala,
                                      plot_vergleich)
from sommerskalen import PER_FILE_JSON, OUTPUT_DIR, collect_summer_maps

JAHR = 2026
# Temperaturbereich, ueber den die neue Skala gelegt wird
T_MIN_NEU, T_MAX_NEU = -20.0, 42.0
# Aufhellung am kalten Ende ueber das bisherige Helligkeitsmaximum hinaus
DL_KALT = 14.0
# Abtastpunkte der Skala und Glaettung des L*-Zielprofils (in Abtastpunkten)
N_SAMPLES = 800
SIGMA_L = 40.0


def lch_to_rgb_im_gamut(L: np.ndarray, C: np.ndarray, h: np.ndarray) -> np.ndarray:
    """Wandelt CIELAB-LCh nach sRGB und haelt dabei L* und Farbton fest.

    Liegt eine Farbe ausserhalb des sRGB-Farbraums, wird nur ihre Buntheit
    reduziert (Bisektion), bis sie darstellbar ist. Ein einfaches Klemmen
    der RGB-Werte wuerde stattdessen Helligkeit und Farbton verschieben.

    Args:
        L: Helligkeit L* je Punkt.
        C: gewuenschte Buntheit C*ab je Punkt.
        h: Farbtonwinkel je Punkt (Bogenmass).

    Returns:
        (N, 3)-Array der Farben (0-255, sRGB).
    """
    def lab(c):
        return np.stack([L, c * np.cos(h), c * np.sin(h)], axis=1)

    def im_gamut(c):
        rgb = colour.XYZ_to_sRGB(colour.Lab_to_XYZ(lab(c)))
        return np.all((rgb >= -1e-4) & (rgb <= 1 + 1e-4), axis=1)

    lo = np.where(im_gamut(C), C, 0.0)
    hi = C.copy()
    for _ in range(30):
        mid = (lo + hi) / 2.0
        ok = im_gamut(mid)
        lo = np.where(ok, mid, lo)
        hi = np.where(ok, hi, mid)
    rgb = colour.XYZ_to_sRGB(colour.Lab_to_XYZ(lab(lo)))
    return np.clip(rgb, 0, 1) * 255.0


def monotone_lineare_skala(colors: np.ndarray, dl_kalt: float = DL_KALT,
                           n_iter: int = 4) -> np.ndarray:
    """Leitet die monotone, wahrnehmungslineare Variante einer Skala ab.

    Je Durchlauf: (1) L*-Zielprofil bilden — ab dem Helligkeitsmaximum der
    Vorlage unveraendert, davor eine Rampe, die am kalten Ende dl_kalt
    ueber dem Maximum beginnt; (2) Farbtonwinkel entlang der Skala monoton
    machen (kleine Rueckwaertsschleifen der Ausgleichskurve wuerden sonst
    Farbabstand kosten, ohne dass sich die Farbe sichtbar weiterbewegt);
    (3) Farben mit Zielhelligkeit im sRGB-Farbraum bilden; (4) auf
    konstante ΔE00-Rate umparametrisieren. Die Umparametrisierung
    verschiebt die Lage des Maximums leicht, deshalb wird iteriert.

    Args:
        colors: (N, 3)-Farbreihe der Vorlage (0-255, sRGB), aequidistant
            ueber der Temperatur.
        dl_kalt: Aufhellung am kalten Ende ueber das Maximum hinaus.
        n_iter: Anzahl Durchlaeufe.

    Returns:
        (N, 3)-Farbreihe der neuen Skala, aequidistant ueber der Temperatur.
    """
    cur = linearize_colors(colors)
    for _ in range(n_iter):
        lab = to_lab(cur)
        l_vorlage = lab[:, 0]
        farbton = np.unwrap(np.arctan2(lab[:, 2], lab[:, 1]))
        buntheit = np.hypot(lab[:, 1], lab[:, 2])

        k = int(np.argmax(l_vorlage))
        l_ziel = l_vorlage.copy()
        if k > 0:
            l_ziel[:k + 1] = np.linspace(l_vorlage[k] + dl_kalt, l_vorlage[k], k + 1)
        l_ziel = np.minimum.accumulate(l_ziel)
        l_ziel = smooth_lightness_profile(l_ziel, sigma=SIGMA_L)

        # Farbton laeuft von Blau (grosser Winkel) nach Rot (kleiner Winkel)
        if farbton[0] >= farbton[-1]:
            farbton = np.maximum.accumulate(farbton[::-1])[::-1]
        else:
            farbton = np.minimum.accumulate(farbton[::-1])[::-1]

        cur = linearize_colors(lch_to_rgb_im_gamut(l_ziel, buntheit, farbton))
    return cur


def ab_temperatur(t: np.ndarray, rgb: np.ndarray, t_start: float) -> tuple:
    """Beschneidet eine Skala auf t >= t_start (Farbe bei t_start interpoliert)."""
    if t_start <= t[0]:
        return t, rgb
    rgb_start = [np.interp(t_start, t, rgb[:, ch]) for ch in range(3)]
    keep = t > t_start
    return np.concatenate([[t_start], t[keep]]), np.vstack([rgb_start, rgb[keep]])


def kennzahlen(name: str, t: np.ndarray, rgb: np.ndarray) -> None:
    """Gibt Monotonie und Gleichmaessigkeit einer Skala auf der Konsole aus."""
    grad = np.arange(np.ceil(t[0]), np.floor(t[-1]) + 1e-9)
    lab = to_lab(np.stack([np.interp(grad, t, rgb[:, ch]) for ch in range(3)], axis=1))
    de = colour.delta_E(lab[:-1], lab[1:], method="CIE 2000")
    dl = np.diff(lab[:, 0])
    print(f"{name}: L* {lab[0, 0]:.0f} -> {lab[-1, 0]:.0f}, "
          f"Änderung je K zwischen {dl.min():+.2f} und {dl.max():+.2f} "
          f"({'monoton' if np.all(dl < 0) or np.all(dl > 0) else 'nicht monoton'}); "
          f"ΔE00 je K: Mittel {de.mean():.2f}, min {de.min():.2f}, "
          f"max {de.max():.2f}, CV {de.std() / de.mean():.2f}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("datum", nargs="?", default="2026-06-28",
                        help="Tag der DWD-Messwertkarten, YYYY-MM-DD "
                             "(Default: 2026-06-28)")
    parser.add_argument("--ab", type=float, default=12.0, metavar="TEMP",
                        help="Darstellung ab dieser Temperatur [°C] (Default: 12)")
    parser.add_argument("--nacht", default="2026-01-11", metavar="DATUM",
                        help="Tag der Tiefstwertkarte, YYYY-MM-DD (Default: "
                             "2026-01-11, die im Mittel kälteste Nacht im "
                             "Datenbestand)")
    args = parser.parse_args()
    target = date.fromisoformat(args.datum)

    # Sommerskala des Jahrgangs als Vorlage
    per_file = load_per_file_rgb_map(PER_FILE_JSON)
    for fn, temp in FEHLMESSUNGEN:
        per_file.get(fn, {}).pop(temp, None)
    t_fine, rgb_fine, _ = interpolierte_skala(collect_summer_maps(per_file)[JAHR])
    t = np.linspace(float(t_fine.min()), float(t_fine.max()), N_SAMPLES)
    vorlage = np.stack([np.interp(t, t_fine, rgb_fine[:, ch]) for ch in range(3)], axis=1)
    neu = monotone_lineare_skala(vorlage)

    # neue Skala ueber ihren Zielbereich legen (dieselbe Farbfolge)
    t_neu = np.linspace(T_MIN_NEU, T_MAX_NEU, len(neu))

    kennzahlen(f"Sommerskala {JAHR}       ", t, vorlage)
    kennzahlen("monoton und linear     ", t_neu, neu)

    # 1. Gleichmaessigkeit der neuen Skala (nur diese, ueber ihren ganzen Bereich)
    skalen = {"neu": (t_neu, neu, analyze_perceptual_uniformity(t_neu, neu))}
    filename = "monotone_skala.png"
    plot_vergleich(
        skalen, OUTPUT_DIR, filename,
        namen={"neu": "monotone, wahrnehmungslineare Variante"},
        kurz={"neu": ""},
        titel=("Wahrnehmungsbezogene Gleichmäßigkeit der monotonen, "
               "wahrnehmungslinearen Variante der Tagesschau-Skala"),
        bar_titel=(f"Farbskala der Variante, abgeleitet aus der "
                   f"Tagesschau-Sommerskala {JAHR}"))
    print(f"  {filename} geschrieben")

    # Karten: alle drei Skalen ueber denselben Ausschnitt, von der
    # Starttemperatur bis zum heissen Ende der Sommerskala. Oberhalb von
    # T_MAX_NEU behaelt die neue Skala ihre Endfarbe. Magma liegt linear
    # ueber dem Ausschnitt.
    t_a, alt_a = ab_temperatur(t, vorlage, args.ab)
    neu_a = np.stack([np.interp(t_a, t_neu, neu[:, ch]) for ch in range(3)], axis=1)
    magma = matplotlib.colormaps["magma"](np.linspace(0.0, 1.0, len(t_a)))[:, :3] * 255.0
    t_magma = np.linspace(float(t_a[0]), float(t_a[-1]), len(t_a))

    # 2. DWD-Messwertkarten in beiden Skalen
    bulk = tagespaare.fetch_bulk()
    iso = target.isoformat()
    observations = tagespaare.observations_for(bulk, iso, "TXK")
    if not observations:
        raise SystemExit(f"Keine DWD-Tageshöchstwerte für {iso} im Cache "
                         f"({tagespaare.START} bis {tagespaare.END}).")
    werte = np.array([v for _, v in observations])
    print(f"DWD-Tageshöchstwerte {iso}: {len(werte)} Stationen, "
          f"{werte.min():.1f} bis {werte.max():.1f} °C, Median {np.median(werte):.1f} °C")

    label = dwd.PARAM_COLUMNS["max"][1]
    kopf = f"{label}\nDeutschland · {target.strftime('%d.%m.%Y')} · DWD-Messwerte "
    for t_skala, rgb, suffix, zusatz in (
            (t_a, alt_a, f"sommerskala{JAHR}", f"in der Tagesschau-Sommerskala {JAHR}"),
            (t_a, neu_a, "monoton_linear", "in der monotonen, wahrnehmungslinearen Variante"),
            (t_magma, magma, "magma", "in der Farbskala Magma")):
        # Colormap braucht aequidistante Stuetzstellen ueber der Temperatur
        t_gl = np.linspace(float(t_skala[0]), float(t_skala[-1]), 512)
        farben = np.stack([np.interp(t_gl, t_skala, rgb[:, ch]) for ch in range(3)], axis=1)
        cmap = LinearSegmentedColormap.from_list(suffix, np.clip(farben / 255.0, 0, 1), N=512)
        out = pfade.DWD_KARTEN / f"dwd_max_{iso}_{suffix}.png"
        render(observations, target, cmap, float(t_gl[0]), float(t_gl[-1]), out,
               title=kopf + zusatz)

    # 3. Tiefstwerte einer kalten Nacht im kalten Teil der neuen Skala
    nacht = date.fromisoformat(args.nacht)
    obs_nacht = tagespaare.observations_for(bulk, nacht.isoformat(), "TNK")
    if not obs_nacht:
        raise SystemExit(f"Keine DWD-Tagestiefstwerte für {nacht.isoformat()} im Cache.")
    werte = np.array([v for _, v in obs_nacht])
    print(f"DWD-Tagestiefstwerte {nacht.isoformat()}: {len(werte)} Stationen, "
          f"{werte.min():.1f} bis {werte.max():.1f} °C, Median {np.median(werte):.1f} °C")
    t_gl = np.linspace(T_MIN_NEU, args.ab, 512)
    farben = np.stack([np.interp(t_gl, t_neu, neu[:, ch]) for ch in range(3)], axis=1)
    cmap = LinearSegmentedColormap.from_list("monoton_linear_kalt",
                                             np.clip(farben / 255.0, 0, 1), N=512)
    out = pfade.DWD_KARTEN / f"dwd_min_{nacht.isoformat()}_monoton_linear.png"
    render(obs_nacht, nacht, cmap, float(t_gl[0]), float(t_gl[-1]), out,
           title=(f"{dwd.PARAM_COLUMNS['min'][1]}\nDeutschland · "
                  f"{nacht.strftime('%d.%m.%Y')} · DWD-Messwerte "
                  f"in der monotonen, wahrnehmungslinearen Variante"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
