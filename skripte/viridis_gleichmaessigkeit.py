"""Wahrnehmungsbezogene Gleichmaessigkeit einer Skala der Viridis-Familie
im Vergleich zur Tagesschau-Sommerskala.

Dieselbe Darstellung wie in sommer_gleichmaessigkeit.py (Skalen,
kumulativer Farbabstand CIEDE2000, Helligkeitsverlauf L*), aber mit einer
Farbskala der Viridis-Familie aus matplotlib (magma, inferno, plasma,
viridis) als zweiter Skala. Sie wird dafuer linear ueber denselben
Temperaturbereich gelegt wie die Sommerskala (Default: ab 12 °C bis zu
ihrem heissen Ende).

Aufruf (im Repo-Verzeichnis, venv):
    python skripte/viridis_gleichmaessigkeit.py                   # Magma, ab 12 °C
    python skripte/viridis_gleichmaessigkeit.py --skala viridis
    python skripte/viridis_gleichmaessigkeit.py --ab 6
"""

import argparse

import colour
import matplotlib
import numpy as np

from scale import load_per_file_rgb_map, analyze_perceptual_uniformity
from sommer_gleichmaessigkeit import (FEHLMESSUNGEN, interpolierte_skala,
                                      plot_vergleich)
from sommerskalen import PER_FILE_JSON, OUTPUT_DIR, collect_summer_maps

JAHR = 2026
N_SAMPLES = 800


def kennzahlen(name: str, t: np.ndarray, rgb: np.ndarray, result: dict) -> None:
    """Gibt Gleichmaessigkeit und Helligkeitsverlauf einer Skala aus."""
    cum = result["cum_de00"]
    gerade = (t - t[0]) / (t[-1] - t[0]) * cum[-1]
    abw = np.abs(cum - gerade) / cum[-1] * 100.0
    l_star = result["L_star"]
    dl = np.diff(l_star)
    lab = colour.XYZ_to_Lab(colour.sRGB_to_XYZ(np.clip(rgb / 255.0, 0, 1)))

    def farbe(x):
        return np.array([np.interp(x, t, lab[:, ch]) for ch in range(3)])

    print(f"{name}: kumulativer ΔE00 {cum[-1]:.0f}, größte Abweichung von der "
          f"Geraden {abw.max():.0f} % (bei {t[abw.argmax()]:.0f} °C), "
          f"mittlere {abw.mean():.0f} %")
    print(f"   L* {l_star[0]:.0f} -> {l_star[-1]:.0f}, "
          f"{'monoton' if np.all(dl >= 0) or np.all(dl <= 0) else 'nicht monoton'}")
    schritte = []
    x = np.ceil(t[0] / 5.0) * 5.0
    while x + 5.0 <= t[-1] + 1e-9:
        de = float(colour.delta_E(farbe(x), farbe(x + 5.0), method="CIE 2000"))
        schritte.append(f"{x:.0f}→{x + 5:.0f}: {de:.1f}")
        x += 5.0
    print("   ΔE00 je 5-K-Schritt: " + ", ".join(schritte))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skala", default="magma",
                        choices=("magma", "inferno", "plasma", "viridis"),
                        help="Farbskala der Viridis-Familie (Default: magma)")
    parser.add_argument("--ab", type=float, default=12.0, metavar="TEMP",
                        help="Auswertung ab dieser Temperatur [°C] (Default: 12)")
    args = parser.parse_args()

    per_file = load_per_file_rgb_map(PER_FILE_JSON)
    for fn, temp in FEHLMESSUNGEN:
        per_file.get(fn, {}).pop(temp, None)
    t_ts, rgb_ts, res_ts = interpolierte_skala(collect_summer_maps(per_file)[JAHR],
                                               t_start=args.ab)

    # Vergleichsskala linear ueber denselben Temperaturbereich
    name = args.skala.capitalize()
    t_vi = np.linspace(float(t_ts.min()), float(t_ts.max()), N_SAMPLES)
    rgb_vi = matplotlib.colormaps[args.skala](np.linspace(0.0, 1.0, N_SAMPLES))[:, :3] * 255.0
    res_vi = analyze_perceptual_uniformity(t_vi, rgb_vi)

    kennzahlen(f"Sommerskala {JAHR}", t_ts, rgb_ts, res_ts)
    kennzahlen(f"{name:<16}", t_vi, rgb_vi, res_vi)

    filename = f"{args.skala}_gleichmaessigkeit_ab{args.ab:g}.png"
    plot_vergleich(
        {"tagesschau": (t_ts, rgb_ts, res_ts), "neu": (t_vi, rgb_vi, res_vi)},
        OUTPUT_DIR, filename, t_start=args.ab,
        namen={"tagesschau": f"Tagesschau-Sommerskala {JAHR}", "neu": name},
        kurz={"tagesschau": str(JAHR), "neu": name},
        titel=(f"Wahrnehmungsbezogene Gleichmäßigkeit von {name} im Vergleich "
               f"zur Tagesschau-Sommerskala {JAHR}"),
        bar_titel=(f"Tagesschau-Sommerskala {JAHR} (interpoliert) und {name} "
                   f"über demselben Temperaturbereich"),
        legende_l="upper left")
    print(f"  {filename} geschrieben")


if __name__ == "__main__":
    main()
