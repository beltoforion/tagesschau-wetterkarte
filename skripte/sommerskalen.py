"""Sommerfarbskalen 2025/2026 und die Verschiebung zwischen den Jahrgaengen.

Datenbasis sind ausschliesslich Wetterkarten (Tag- und Nachtkarten) aus dem
meteorologischen Sommer (1. Juni bis 31. August). Innerhalb eines Sommers
wechselt die Redaktion die Skala nicht saisonal — mit dieser Datenbasis ist
sichergestellt, dass kein saisonaler Skalenwechsel im Datensatz steckt und
die Temperatur als Kurvenparameter aussagekraeftig ist.

Je Jahrgang wird die kontinuierliche Sommerfarbskala rekonstruiert
(Median je Grad + robuster Glaettungsspline im CIELAB-Raum, wie in
scale.py). Die Verschiebung zwischen den Jahrgaengen wird direkt an den
beiden kontinuierlichen Skalen bestimmt: fuer ein durchgestimmtes delta-t
wird der mittlere Farbabstand (CIEDE2000) zwischen s2025(t) und
s2026(t + delta-t) ueber den gemeinsamen Temperaturbereich berechnet —
Temperaturen ausserhalb der jeweiligen min/max-Grenzen bleiben aussen vor
(keine Extrapolation). Das delta-t mit dem kleinsten mittleren dE00 ist
die gesuchte Skalenverschiebung.

Aufruf (im Repo-Verzeichnis, venv):
    python skripte/sommerskalen.py            # Tag- und Nachtkarten
    python skripte/sommerskalen.py --nur-tag  # nur Tagestemperaturkarten
"""

import argparse
import re
from pathlib import Path
from typing import Dict, List, Tuple

import colour
import matplotlib.pyplot as plt
import matplotlib.ticker as tck
import numpy as np

from scale import (load_per_file_rgb_map, compute_color_scale,
                   fit_color_spline_lab, plot_color_scale_bar)

import pfade

PER_FILE_JSON = str(pfade.PER_FILE_JSON)
OUTPUT_DIR = str(pfade.ERGEBNISSE_KARTEN)

# meteorologischer Sommer: Juni, Juli, August
SUMMER_MONTHS = (6, 7, 8)
FILENAME_RE = re.compile(r"^(tag|nacht)-(\d{4})-(\d{2})-(\d{2})\.")

# Suchbereich und Schrittweite der Verschiebung
DELTA_RANGE = 15.0
DELTA_STEP = 0.05
# Mindestueberlappung der Temperaturbereiche, damit ein delta-t bewertet wird
MIN_OVERLAP = 10.0


def collect_summer_maps(per_file: Dict[str, Dict[int, List[Tuple[float, float, float]]]],
                        only_kind: str = None
                        ) -> Dict[int, Dict[int, List[Tuple[float, float, float]]]]:
    """Aggregiert die Messwerte der Sommerkarten getrennt nach Jahrgang.

    Args:
        per_file: Zuordnung Dateiname -> {Temperatur -> Messwerte}.
        only_kind: optional "tag" oder "nacht" — beschraenkt die Datenbasis
            auf diesen Kartentyp; None nimmt beide.

    Returns:
        Zuordnung Jahr -> {Temperatur -> Messwerte} (nur Sommermonate).
    """
    by_year: Dict[int, Dict[int, List[Tuple[float, float, float]]]] = {}
    n_files: Dict[int, Dict[str, int]] = {}
    for fn, m in sorted(per_file.items()):
        match = FILENAME_RE.match(fn)
        if not match:
            print(f"  übersprungen (kein Datum im Namen): {fn}")
            continue
        kind, year, month = match.group(1), int(match.group(2)), int(match.group(3))
        if month not in SUMMER_MONTHS:
            continue
        if only_kind is not None and kind != only_kind:
            continue
        agg = by_year.setdefault(year, {})
        for t, vlist in m.items():
            agg.setdefault(int(t), []).extend(tuple(v) for v in vlist)
        n_files.setdefault(year, {"tag": 0, "nacht": 0})[kind] += 1

    for year in sorted(by_year):
        nf = n_files[year]
        temps = sorted(by_year[year])
        print(f"Sommer {year}: {nf['tag']} Tagkarten, {nf['nacht']} Nachtkarten, "
              f"Temperaturen {temps[0]} bis {temps[-1]} °C")
    return by_year


def lab_curve(t_fine: np.ndarray, rgb_fine: np.ndarray):
    """Erzeugt einen CIELAB-Interpolator ueber die kontinuierliche Skala.

    Args:
        t_fine: Temperaturraster der Ausgleichskurve.
        rgb_fine: (M, 3)-Array der Kurvenpunkte (0-255, sRGB).

    Returns:
        Funktion t -> (len(t), 3)-Lab-Array (lineare Interpolation auf dem
        feinen Raster; ausserhalb des Rasters undefiniert — Aufrufer muss
        den Gueltigkeitsbereich einhalten).
    """
    lab_fine = colour.XYZ_to_Lab(colour.sRGB_to_XYZ(np.clip(rgb_fine / 255.0, 0, 1)))

    def f(t: np.ndarray) -> np.ndarray:
        return np.stack([np.interp(t, t_fine, lab_fine[:, ch]) for ch in range(3)], axis=1)

    return f


def similarity_scan(t_a: np.ndarray, lab_a,
                    t_b: np.ndarray, lab_b) -> Tuple[np.ndarray, np.ndarray]:
    """Berechnet den mittleren Farbabstand beider Skalen je Verschiebung.

    Verglichen wird skala_a(t) mit skala_b(t + delta) fuer alle t des
    gemeinsamen Gueltigkeitsbereichs; Temperaturen ausserhalb der min/max-
    Grenzen einer der beiden Skalen werden ignoriert.

    Args:
        t_a: Temperaturraster der Skala A (aufsteigend).
        lab_a: Lab-Interpolator der Skala A (aus lab_curve()).
        t_b: Temperaturraster der Skala B.
        lab_b: Lab-Interpolator der Skala B.

    Returns:
        Tupel (deltas, mean_de): getestete Verschiebungen und der jeweils
        mittlere dE00 (NaN, wenn die Ueberlappung unter MIN_OVERLAP liegt).
    """
    deltas = np.arange(-DELTA_RANGE, DELTA_RANGE + 1e-9, DELTA_STEP)
    mean_de = np.full(deltas.shape, np.nan)

    for i, d in enumerate(deltas):
        lo = max(t_a.min(), t_b.min() - d)
        hi = min(t_a.max(), t_b.max() - d)
        if hi - lo < MIN_OVERLAP:
            continue
        t = np.arange(lo, hi + 1e-9, 0.1)
        de = colour.delta_E(lab_a(t), lab_b(t + d), method="CIE 2000")
        mean_de[i] = float(np.mean(de))

    return deltas, mean_de


def _de_num(value: float, fmt: str = ".2f") -> str:
    """Formatiert eine Zahl deutsch: Dezimalkomma und typografisches Minus."""
    return format(value, fmt).replace(".", ",").replace("-", "−")


def plot_comparison(scales: dict, deltas: np.ndarray, mean_de: np.ndarray,
                    best_delta: float, best_de: float,
                    output_dir: str,
                    filename: str = "sommer_skalenvergleich.png") -> None:
    """Zeichnet den Vergleich der Sommerskalen als Argumentation in drei Schritten.

    1. Beide kontinuierlichen Skalen auf gemeinsamer Temperaturachse; schraege
       Hilfslinien verbinden t (aelterer Jahrgang) mit t + delta-t* (juengerer).
    2. Juengere Skala um delta-t* zurueckgeschoben — dieselben Hilfslinien
       stehen jetzt senkrecht.
    3. Mittlerer dE00 ueber der getesteten Verschiebung mit Minimum.

    Die Farbbalken zeigen die Skalen unveraendert; Akzentfarbe (firebrick)
    traegt in allen drei Feldern nur die gefundene Verschiebung.

    Args:
        scales: Jahr -> (t_fine, rgb_fine) der kontinuierlichen Skalen.
        deltas: getestete Verschiebungen.
        mean_de: mittlerer dE00 je Verschiebung.
        best_delta: Verschiebung mit minimalem dE00.
        best_de: minimaler mittlerer dE00.
        output_dir: Ausgabeverzeichnis.
        filename: Dateiname der Grafik.
    """
    (y_a, (t_a, rgb_a)), (y_b, (t_b, rgb_b)) = sorted(scales.items())

    accent = "firebrick"
    shift_abs = _de_num(abs(best_delta))
    shift_signed = _de_num(best_delta, "+.2f")
    warmer = best_delta >= 0
    word_temp = "höheren" if warmer else "niedrigeren"
    word_dir = "links" if warmer else "rechts"

    fig = plt.figure(figsize=(11, 8.6), constrained_layout=True)
    fig.get_layout_engine().set(h_pad=0.09)
    gs = fig.add_gridspec(3, 1, height_ratios=[1.0, 1.0, 1.0])
    ax_raw = fig.add_subplot(gs[0])
    ax_shift = fig.add_subplot(gs[1], sharex=ax_raw)
    ax_de = fig.add_subplot(gs[2])

    # senkrechte Aufteilung der Balkenfelder: aelterer Jahrgang oben,
    # juengerer unten, dazwischen ein Zwischenraum fuer die Hilfslinien
    bar_hi = (1.38, 2.0)
    bar_lo = (0.0, 0.62)
    gap_mid = (bar_lo[1] + bar_hi[0]) / 2.0

    def draw_bar(ax, t, rgb, y0, y1):
        gradient = np.clip(rgb / 255.0, 0, 1)[np.newaxis, :, :]
        ax.imshow(gradient, aspect="auto", interpolation="bilinear",
                  extent=(float(t.min()), float(t.max()), y0, y1), zorder=3)

    # Hilfslinien alle 5 K, soweit t und t + delta-t* in beiden Skalen liegen
    guides = [float(t) for t in np.arange(np.ceil(t_a.min() / 5.0) * 5.0, t_a.max(), 5.0)
              if t_a.min() < t and t_b.min() <= t + best_delta <= t_b.max()]
    example = 20.0 if 20.0 in guides else (guides[len(guides) // 2] if guides else None)

    def draw_guides(ax, offset):
        for t in guides:
            hot = t == example
            ax.plot([t, t + offset], [bar_hi[0], bar_lo[1]], "-o",
                    color=accent if hot else "0.35",
                    linewidth=2.0 if hot else 1.0,
                    markersize=5.0 if hot else 3.0, zorder=4, clip_on=False)

    x_lo = min(t_a.min(), t_b.min() - best_delta) - 1
    x_hi = max(t_a.max(), t_b.max()) + 1

    # Feld 1: beide Skalen unverschoben — die Hilfslinien laufen schraeg
    draw_bar(ax_raw, t_a, rgb_a, *bar_hi)
    draw_bar(ax_raw, t_b, rgb_b, *bar_lo)
    draw_guides(ax_raw, best_delta)
    if example is not None:
        ax_raw.annotate(f"{shift_signed} K", xy=(example + best_delta / 2.0, gap_mid),
                        xytext=(14 if warmer else -14, 0), textcoords="offset points",
                        ha="left" if warmer else "right", va="center", fontsize=10)
    ax_raw.set_yticks([sum(bar_lo) / 2.0, sum(bar_hi) / 2.0])
    ax_raw.set_yticklabels([f"Sommer {y_b}", f"Sommer {y_a}"])
    ax_raw.set_xlabel("Temperatur [°C]")
    ax_raw.set_title(f"1. Gemessen: Die Farbbänder liegen {y_b} bei {word_temp} "
                     f"Temperaturen als {y_a}", fontsize=11, loc="left")

    # Feld 2: juengere Skala zurueckgeschoben — die Hilfslinien stehen senkrecht
    draw_bar(ax_shift, t_a, rgb_a, *bar_hi)
    draw_bar(ax_shift, t_b - best_delta, rgb_b, *bar_lo)
    draw_guides(ax_shift, 0.0)
    # Pfeil vom urspruenglichen zum verschobenen Balkenende (auf der freien Seite)
    x_from = float(t_b.max() if warmer else t_b.min())
    y_arrow = bar_lo[0] + 0.3 * (bar_lo[1] - bar_lo[0])
    ax_shift.plot([x_from, x_from], bar_lo, color="0.35", linestyle=":", linewidth=1.0)
    ax_shift.annotate("", xy=(x_from - best_delta, y_arrow), xytext=(x_from, y_arrow),
                      arrowprops=dict(arrowstyle="-|>", color=accent, linewidth=1.6,
                                      shrinkA=0, shrinkB=1, mutation_scale=13))
    ax_shift.text(x_from - best_delta / 2.0, bar_lo[0] + 0.72 * (bar_lo[1] - bar_lo[0]),
                  f"{shift_abs} K", ha="center", va="center", fontsize=10)
    ax_shift.set_yticks([sum(bar_lo) / 2.0, sum(bar_hi) / 2.0])
    ax_shift.set_yticklabels([f"Sommer {y_b},\nverschoben", f"Sommer {y_a}"])
    ax_shift.set_xlabel(f"Temperatur [°C] der Skala {y_a}")
    ax_shift.set_title(f"2. Gegenprobe: Skala {y_b} um {shift_abs} K nach {word_dir} geschoben – "
                       f"so decken sich beide Skalen am besten", fontsize=11, loc="left")

    for ax in (ax_raw, ax_shift):
        ax.set_xlim(x_lo, x_hi)
        ax.set_ylim(-0.12, 2.12)
        ax.xaxis.set_major_locator(tck.MultipleLocator(5))
        ax.xaxis.set_minor_locator(tck.MultipleLocator(1))

    # Feld 3: mittlerer Farbabstand ueber der Verschiebung
    de_zero = float(mean_de[np.argmin(np.abs(deltas))])
    ax_de.plot(deltas, mean_de, color="gray", linewidth=1.8)
    ax_de.axvline(best_delta, color=accent, linestyle=":", linewidth=1.2, alpha=0.8)
    ax_de.plot([best_delta], [best_de], "o", color=accent, markersize=7, zorder=5)
    y_top = float(np.nanmax(mean_de)) * 1.06
    ax_de.annotate(f"kleinster Farbabstand bei Δt = {shift_signed} K\n"
                   f"(mittlerer ΔE₀₀ = {_de_num(best_de)})",
                   xy=(best_delta, 0.82 * y_top), xytext=(9 if warmer else -9, 0),
                   textcoords="offset points", ha="left" if warmer else "right",
                   va="center", fontsize=10)
    if not np.isnan(de_zero):
        ax_de.plot([0.0], [de_zero], "o", markerfacecolor="white", markeredgecolor="gray",
                   markeredgewidth=1.5, markersize=7, zorder=5)
        ax_de.annotate(f"ohne Verschiebung: ΔE₀₀ = {_de_num(de_zero)}", xy=(0.0, de_zero),
                       xytext=(-9 if warmer else 9, -9), textcoords="offset points",
                       ha="right" if warmer else "left", va="top", fontsize=10)
    ax_de.set_ylim(0.0, y_top)
    ax_de.xaxis.set_major_locator(tck.MultipleLocator(5))
    ax_de.xaxis.set_minor_locator(tck.MultipleLocator(1))
    ax_de.set_xlabel(f"Verschiebung Δt der Skala {y_b} gegenüber {y_a} [K]")
    ax_de.set_ylabel("mittlerer Farbabstand ΔE₀₀")
    ax_de.set_title(f"3. Herleitung: Bei Δt = {shift_signed} K ist der mittlere Farbabstand "
                    f"beider Skalen am kleinsten", fontsize=11, loc="left")
    ax_de.grid(True, linestyle=":", alpha=0.5)

    fig.suptitle(f"Sommerfarbskala der Tagesschau: {y_b} um {shift_abs} K "
                 f"gegenüber {y_a} verschoben", fontsize=13)

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    plt.savefig(Path(output_dir) / filename, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--nur-tag", action="store_true",
                        help="nur Tagestemperaturkarten verwenden (ohne Nachtkarten)")
    args = parser.parse_args()
    only_kind = "tag" if args.nur_tag else None
    suffix = "_tag" if args.nur_tag else ""
    if args.nur_tag:
        print("Datenbasis: nur Tagestemperaturkarten (tag-*)")

    per_file = load_per_file_rgb_map(PER_FILE_JSON)
    by_year = collect_summer_maps(per_file, only_kind=only_kind)

    years = sorted(by_year)
    if len(years) != 2:
        raise SystemExit(f"Erwarte genau zwei Sommer-Jahrgänge, gefunden: {years}")

    # kontinuierliche Sommerskala je Jahrgang rekonstruieren
    scales = {}
    for year in years:
        rgb_map = by_year[year]
        temps, scale_rgb = compute_color_scale(rgb_map)
        counts = np.array([len(rgb_map[int(t)]) for t in temps], dtype=float)
        t_fine, rgb_fine = fit_color_spline_lab(temps, scale_rgb, counts=counts)
        scales[year] = (t_fine, rgb_fine)
        plot_color_scale_bar(temps, scale_rgb, t_fine, rgb_fine,
                             output_dir=OUTPUT_DIR,
                             filename=f"farbskala_sommer_{year}{suffix}.png")
        print(f"  farbskala_sommer_{year}{suffix}.png geschrieben "
              f"({len(temps)} Stützpunkte, {int(temps.min())} bis {int(temps.max())} °C)")

    # Aehnlichkeit der kontinuierlichen Skalen fuer beliebige Verschiebungen
    (y_a, (t_a, rgb_a)), (y_b, (t_b, rgb_b)) = sorted(scales.items())
    deltas, mean_de = similarity_scan(t_a, lab_curve(t_a, rgb_a),
                                      t_b, lab_curve(t_b, rgb_b))

    valid = ~np.isnan(mean_de)
    i_best = int(np.nanargmin(mean_de))
    best_delta, best_de = float(deltas[i_best]), float(mean_de[i_best])
    de_zero = float(mean_de[np.argmin(np.abs(deltas))])

    print()
    print(f"Verschiebungs-Scan: Δt von {-DELTA_RANGE:g} bis {+DELTA_RANGE:g} K "
          f"in {DELTA_STEP:g}-K-Schritten, {int(valid.sum())} bewertete Verschiebungen "
          f"(Mindestüberlappung {MIN_OVERLAP:g} K)")
    print(f"  ohne Verschiebung (Δt = 0):     mittlerer ΔE00 = {de_zero:.2f}")
    print(f"  beste Übereinstimmung:          Δt* = {best_delta:+.2f} K, "
          f"mittlerer ΔE00 = {best_de:.2f}")
    print(f"  Lesart: die Farbe bei t °C der Sommerskala {y_a} liegt in der "
          f"Sommerskala {y_b} bei t {best_delta:+.2f} K.")

    plot_comparison(scales, deltas, mean_de, best_delta, best_de, OUTPUT_DIR,
                    filename=f"sommer_skalenvergleich{suffix}.png")
    print(f"  sommer_skalenvergleich{suffix}.png geschrieben")


if __name__ == "__main__":
    main()
