"""Wahrnehmungsbezogene Gleichmaessigkeit der Sommerfarbskalen.

Bewusst reduzierte Grafik mit drei Zeilen ueber gemeinsamer Temperaturachse:

  1. die Skala selbst mit Temperaturwerten (ohne --jahr: die Skalen aller
     Jahrgaenge untereinander),
  2. der kumulative Farbabstand (CIEDE2000) ueber der Temperatur, also die
     entlang der Skala aufsummierte Farbaenderung — bei einer
     wahrnehmungsbezogen gleichmaessigen Skala waere das eine Gerade,
  3. der Helligkeitsverlauf L* (CIELAB).

Datenbasis sind die Tag- und Nachtkarten des meteorologischen Sommers
(wie in sommerskalen.py). Standardmaessig wird die interpolierte Skala
ausgewertet: die Ausgleichskurve durch die Medianfarben je Grad (robuster
Glaettungsspline im CIELAB-Raum, fit_color_spline_lab() aus scale.py) —
dieselbe kontinuierliche Skala, die sommerskalen.py vergleicht. Mit
--gemessen werden stattdessen die Medianfarben selbst gezeigt; dann sind
die Farbbaender der Skala als Stufen sichtbar.

Aufruf (im Repo-Verzeichnis, venv):
    python skripte/sommer_gleichmaessigkeit.py                # 2025 und 2026 in einem Bild
    python skripte/sommer_gleichmaessigkeit.py --jahr 2026    # nur ein Jahrgang
    python skripte/sommer_gleichmaessigkeit.py --jahr 2026 --gemessen  # Medianfarben je Grad
    python skripte/sommer_gleichmaessigkeit.py --ab 12        # Auswertung erst ab 12 °C
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as tck
import numpy as np

from scale import (load_per_file_rgb_map, compute_color_scale,
                   fit_color_spline_lab, analyze_perceptual_uniformity)
from sommerskalen import (PER_FILE_JSON, OUTPUT_DIR, FILENAME_RE,
                          SUMMER_MONTHS, collect_summer_maps)

# Bekannte Fehlmessungen der Texterkennung: (Dateiname, Temperatur).
# nacht-2026-07-24.webp: die OCR hat rechts unten im Kartengelaende eine "4"
# erkannt, an der Stelle steht kein Temperaturlabel (siehe *_ocr.png).
FEHLMESSUNGEN = {("nacht-2026-07-24.webp", 4)}

FARBE_KURVE = "0.25"
FARBE_REFERENZ = "0.55"
# Vergleichsbild: aelterer Jahrgang grau, juengerer dunkel — bewusst
# unbunt, damit die Linien nicht mit den Skalenfarben konkurrieren
FARBEN_VERGLEICH = ("0.60", "0.10")


def plot_gleichmaessigkeit(year: int, bar_title: str,
                           temps: np.ndarray, scale_rgb: np.ndarray,
                           result: dict, output_dir: str, filename: str,
                           t_fine: np.ndarray = None,
                           rgb_fine: np.ndarray = None) -> None:
    """Zeichnet Skala, kumulativen Farbabstand und Helligkeitsverlauf.

    Args:
        year: Jahrgang der Sommerskala (fuer die Titel).
        bar_title: Titel der Skalenzeile.
        temps: Temperaturen der ausgewerteten Skalenpunkte (aufsteigend).
        scale_rgb: (N, 3)-Array der Skalenfarben an diesen Punkten (0-255).
        result: Ergebnis-Dict aus analyze_perceptual_uniformity() fuer
            temps/scale_rgb.
        output_dir: Ausgabeverzeichnis.
        filename: Dateiname der Grafik.
        t_fine: feines Temperaturraster der interpolierten Skala; None,
            wenn die gemessenen Skalenpunkte dargestellt werden.
        rgb_fine: (M, 3)-Array der interpolierten Skala auf t_fine (0-255).
    """
    interpoliert = t_fine is not None
    t_min, t_max = float(temps.min()), float(temps.max())
    cum = result["cum_de00"]
    stil = "-" if interpoliert else "-o"

    # Leerzeilen im Raster statt hspace: unter der Skala stehen
    # Temperaturwerte, unter dem mittleren Feld nicht
    fig = plt.figure(figsize=(11, 7.2))
    gs = fig.add_gridspec(5, 1, height_ratios=[0.55, 0.50, 2.0, 0.38, 1.6],
                          hspace=0.0, left=0.07, right=0.985,
                          top=0.885, bottom=0.075)
    ax_bar = fig.add_subplot(gs[0])
    ax_cum = fig.add_subplot(gs[2], sharex=ax_bar)
    ax_l = fig.add_subplot(gs[4], sharex=ax_bar)
    ax_cum.tick_params(axis="x", labelbottom=False)

    # Zeile 1: die Skala
    if interpoliert:
        gradient = np.clip(rgb_fine / 255.0, 0, 1)[np.newaxis, :, :]
        ax_bar.imshow(gradient, aspect="auto", interpolation="bilinear",
                      extent=(float(t_fine.min()), float(t_fine.max()), 0, 1))
        x_lim = (t_min, t_max)
    else:
        # ein Feld je Grad; Grade ohne Messung bleiben als schraffierte
        # Luecke sichtbar
        vorhanden = {int(t) for t in temps}
        for t in range(int(t_min), int(t_max) + 1):
            if t not in vorhanden:
                ax_bar.axvspan(t - 0.5, t + 0.5, facecolor="white",
                               edgecolor="0.7", hatch="////", linewidth=0)
        for t, rgb in zip(temps, scale_rgb):
            ax_bar.axvspan(t - 0.5, t + 0.5, linewidth=0,
                           color=np.clip(rgb / 255.0, 0, 1))
        x_lim = (t_min - 0.5, t_max + 0.5)
    ax_bar.set_ylim(0, 1)
    ax_bar.set_yticks([])
    ax_bar.tick_params(axis="x", labelbottom=True)
    ax_bar.set_title(bar_title, fontsize=11, loc="left")

    # Zeile 2: kumulativer Farbabstand mit Gerade als Referenz
    ax_cum.plot([t_min, t_max], [0.0, cum[-1]], "--", color=FARBE_REFERENZ,
                linewidth=1.3, label="gleichmäßige Skala (Referenz)")
    ax_cum.plot(temps, cum, stil, color=FARBE_KURVE, linewidth=1.8,
                markersize=3.5, label=f"Sommerskala {year}")
    ax_cum.set_ylim(0, cum[-1] * 1.06)
    ax_cum.set_ylabel("kumulativer ΔE₀₀")
    ax_cum.legend(loc="upper left", fontsize=10, frameon=False,
                  handlelength=2.6)
    ax_cum.set_title("Kumulativer Farbabstand ΔE₀₀ (CIEDE2000) vom kalten "
                     "Ende der Skala", fontsize=11, loc="left")

    # Zeile 3: Helligkeitsverlauf
    ax_l.plot(temps, result["L_star"], stil, color=FARBE_KURVE, linewidth=1.8,
              markersize=3.5)
    ax_l.set_ylabel("Helligkeit L*")
    ax_l.set_xlabel("Temperatur [°C]")
    ax_l.set_title("Helligkeitsverlauf L* (CIELAB)", fontsize=11, loc="left")

    for ax in (ax_cum, ax_l):
        ax.grid(True, linestyle=":", color="0.8", linewidth=0.8)
        ax.set_axisbelow(True)
    for ax in (ax_bar, ax_cum, ax_l):
        ax.xaxis.set_major_locator(tck.MultipleLocator(2))
        ax.xaxis.set_minor_locator(tck.MultipleLocator(1))
        ax.tick_params(labelsize=10)
    ax_bar.set_xlim(*x_lim)

    fig.suptitle(f"Wahrnehmungsbezogene Gleichmäßigkeit der "
                 f"Tagesschau-Sommerfarbskala {year}", fontsize=13, y=0.975)

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    plt.savefig(Path(output_dir) / filename, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_vergleich(skalen: dict, output_dir: str, filename: str,
                   t_start: float = None, namen: dict = None,
                   kurz: dict = None, titel: str = None,
                   bar_titel: str = None,
                   legende_l: str = "lower left") -> None:
    """Zeichnet mehrere Skalen (z.B. die Jahrgaenge) in ein Bild.

    Oben die Skalen untereinander, darunter je eine Kurve pro Jahrgang fuer
    den kumulativen Farbabstand (mit duenn gestrichelter Referenzgerade in
    derselben Farbe) und fuer den Helligkeitsverlauf.

    Args:
        skalen: Schluessel (z.B. Jahr) -> (t_fine, rgb_fine, result);
            result ist das Ergebnis von analyze_perceptual_uniformity()
            fuer t_fine/rgb_fine. Gezeichnet wird in der Reihenfolge des
            Dicts; die erste Skala grau, die zweite dunkel. Eine einzelne
            Skala wird dunkel gezeichnet.
        output_dir: Ausgabeverzeichnis.
        filename: Dateiname der Grafik.
        t_start: gemeinsame Starttemperatur der Auswertung (nur fuer den
            Titel; None = jede Skala ab ihrem kalten Ende).
        namen: Schluessel -> Name in der Legende (Default:
            "Sommerskala <Schluessel>").
        kurz: Schluessel -> Beschriftung links neben der Skala (Default:
            der Schluessel selbst).
        titel: Gesamttitel (Default: Titel fuer die Sommerskalen).
        bar_titel: Titel der Skalenzeile (Default: Sommerskalen).
        legende_l: Position der Legende im Helligkeitsfeld.
    """
    jahre = list(skalen)
    namen = namen or {j: f"Sommerskala {j}" for j in jahre}
    kurz = kurz or {j: str(j) for j in jahre}
    farben = dict(zip(jahre, FARBEN_VERGLEICH[-len(jahre):]))
    t_min = min(float(skalen[j][0].min()) for j in jahre)
    t_max = max(float(skalen[j][0].max()) for j in jahre)

    einzeln = len(jahre) == 1
    fig = plt.figure(figsize=(11, 7.2 if einzeln else 7.7))
    gs = fig.add_gridspec(5, 1,
                          height_ratios=[0.55 if einzeln else 1.0, 0.50, 2.0, 0.38, 1.6],
                          hspace=0.0, left=0.07, right=0.985,
                          top=0.89, bottom=0.07)
    ax_bar = fig.add_subplot(gs[0])
    ax_cum = fig.add_subplot(gs[2], sharex=ax_bar)
    ax_l = fig.add_subplot(gs[4], sharex=ax_bar)
    ax_cum.tick_params(axis="x", labelbottom=False)

    # Zeile 1: die Skalen untereinander, aeltester Jahrgang oben
    n = len(jahre)
    hoehe, luecke = 1.0, 0.16
    y_mitten = []
    for i, jahr in enumerate(jahre):
        t_fine, rgb_fine, _ = skalen[jahr]
        y1 = (n - i) * (hoehe + luecke) - luecke
        y0 = y1 - hoehe
        y_mitten.append((y0 + y1) / 2)
        gradient = np.clip(rgb_fine / 255.0, 0, 1)[np.newaxis, :, :]
        ax_bar.imshow(gradient, aspect="auto", interpolation="bilinear",
                      extent=(float(t_fine.min()), float(t_fine.max()), y0, y1))
    ax_bar.set_ylim(0, n * (hoehe + luecke) - luecke)
    ax_bar.set_yticks(y_mitten)
    ax_bar.set_yticklabels([kurz[j] for j in jahre])
    ax_bar.tick_params(axis="y", length=0)
    ax_bar.tick_params(axis="x", labelbottom=True)
    for seite in ("top", "right", "left"):
        ax_bar.spines[seite].set_visible(False)
    ax_bar.set_title(bar_titel or "Interpolierte Sommerfarbskalen "
                     "(Ausgleichskurven durch die Messwerte)",
                     fontsize=11, loc="left")

    # Zeile 2: kumulativer Farbabstand, je Jahrgang mit eigener Referenz
    cum_max = 0.0
    for jahr in jahre:
        t_fine, _, result = skalen[jahr]
        cum = result["cum_de00"]
        cum_max = max(cum_max, float(cum[-1]))
        # einzelne Skala: Referenz hell ueber die Kurve legen, sonst
        # verschwindet sie hinter einer nahezu geraden Kurve
        ax_cum.plot([t_fine.min(), t_fine.max()], [0.0, cum[-1]], "--",
                    color="0.80" if einzeln else farben[jahr], linewidth=1.1,
                    zorder=3 if einzeln else 1.5)
        ax_cum.plot(t_fine, cum, "-", color=farben[jahr], linewidth=2.0,
                    label=namen[jahr])
    ax_cum.plot([], [], "--", color="0.80" if einzeln else "0.35", linewidth=1.1,
                label=("gestrichelt: gleichmäßige Skala (Referenz)" if einzeln else
                       "jeweils gestrichelt: gleichmäßige Skala (Referenz)"))
    ax_cum.set_ylim(0, cum_max * 1.06)
    ax_cum.set_ylabel("kumulativer ΔE₀₀")
    ax_cum.legend(loc="upper left", fontsize=10, frameon=False,
                  handlelength=2.6)
    if t_start is not None:
        start = f"ab {t_start:g} °C"
    elif einzeln:
        start = "vom kalten Ende der Skala"
    else:
        start = "vom kalten Ende der jeweiligen Skala"
    ax_cum.set_title(f"Kumulativer Farbabstand ΔE₀₀ (CIEDE2000) {start}",
                     fontsize=11, loc="left")

    # Zeile 3: Helligkeitsverlauf
    for jahr in jahre:
        t_fine, _, result = skalen[jahr]
        ax_l.plot(t_fine, result["L_star"], "-", color=farben[jahr],
                  linewidth=2.0, label=namen[jahr])
    ax_l.set_ylabel("Helligkeit L*")
    ax_l.set_xlabel("Temperatur [°C]")
    if not einzeln:
        ax_l.legend(loc=legende_l, fontsize=10, frameon=False,
                    handlelength=2.6)
    ax_l.set_title("Helligkeitsverlauf L* (CIELAB)", fontsize=11, loc="left")

    for ax in (ax_cum, ax_l):
        ax.grid(True, linestyle=":", color="0.8", linewidth=0.8)
        ax.set_axisbelow(True)
    # bei grosser Spannweite (z.B. Ganzjahresskala) nur alle 5 K beschriften
    schritt = 2 if t_max - t_min <= 45 else 5
    for ax in (ax_bar, ax_cum, ax_l):
        ax.xaxis.set_major_locator(tck.MultipleLocator(schritt))
        ax.xaxis.set_minor_locator(tck.MultipleLocator(1))
        ax.tick_params(labelsize=10)
    ax_bar.set_xlim(t_min, t_max)

    fig.suptitle(titel or ("Wahrnehmungsbezogene Gleichmäßigkeit der "
                           "Tagesschau-Sommerfarbskalen "
                           + " und ".join(str(j) for j in jahre)),
                 fontsize=13, y=0.975)

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    plt.savefig(Path(output_dir) / filename, dpi=200, bbox_inches="tight")
    plt.close(fig)


def interpolierte_skala(rgb_map: dict, t_start: float = None) -> tuple:
    """Rekonstruiert die interpolierte Skala und wertet sie aus.

    Args:
        rgb_map: Zuordnung Temperatur -> Messwerte eines Jahrgangs.
        t_start: Starttemperatur der Auswertung. Die Ausgleichskurve wird
            immer aus allen Messwerten bestimmt und erst danach auf
            t >= t_start beschnitten (None = ganze Skala).

    Returns:
        Tupel (t_fine, rgb_fine, result): Ausgleichskurve wie in
        sommerskalen.py und die Uniformitaetsanalyse auf ihrem feinen
        Temperaturraster (Farbabstand entlang der Kurve).
    """
    temps, scale_rgb = compute_color_scale(rgb_map)
    counts = np.array([len(rgb_map[int(t)]) for t in temps], dtype=float)
    t_fine, rgb_fine = fit_color_spline_lab(temps, scale_rgb, counts=counts)
    if t_start is not None and t_start > t_fine.min():
        rgb_start = [np.interp(t_start, t_fine, rgb_fine[:, ch]) for ch in range(3)]
        keep = t_fine > t_start
        t_fine = np.concatenate([[t_start], t_fine[keep]])
        rgb_fine = np.vstack([rgb_start, rgb_fine[keep]])
    # keine Bootstrap-Unsicherheit noetig: die Grafik zeigt nur Summe und L*
    return t_fine, rgb_fine, analyze_perceptual_uniformity(t_fine, rgb_fine)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--jahr", type=int, default=None,
                        help="nur diesen Jahrgang zeigen (Default: alle "
                             "Jahrgänge in einem Bild)")
    parser.add_argument("--ab", type=float, default=None, metavar="TEMP",
                        help="Auswertung erst ab dieser Temperatur [°C] "
                             "(Default: ganze Skala)")
    parser.add_argument("--gemessen", action="store_true",
                        help="Medianfarben je Grad statt der interpolierten "
                             "Skala auswerten")
    args = parser.parse_args()

    per_file = load_per_file_rgb_map(PER_FILE_JSON)
    for fn, t in FEHLMESSUNGEN:
        if per_file.get(fn, {}).pop(t, None) is not None:
            print(f"Fehlmessung ausgeschlossen: {fn}, {t} °C")

    by_year = collect_summer_maps(per_file)
    ab_suffix = "" if args.ab is None else f"_ab{args.ab:g}"

    if args.jahr is None:
        if args.gemessen:
            raise SystemExit("--gemessen gibt es nur zusammen mit --jahr.")
        skalen = {jahr: interpolierte_skala(by_year[jahr], t_start=args.ab)
                  for jahr in sorted(by_year)}  # aeltester Jahrgang zuerst
        for jahr, (t_fine, _, result) in skalen.items():
            i_max = int(np.argmax(result["L_star"]))
            print(f"Sommerskala {jahr}: {t_fine.min():.0f} bis "
                  f"{t_fine.max():.0f} °C, kumulativer ΔE00 "
                  f"{result['cum_de00'][-1]:.1f}, L* maximal "
                  f"{result['L_star'][i_max]:.1f} bei {t_fine[i_max]:.0f} °C")
        filename = f"sommer_gleichmaessigkeit{ab_suffix}.png"
        plot_vergleich(skalen, OUTPUT_DIR, filename, t_start=args.ab)
        print(f"  {filename} geschrieben")
        return

    if args.jahr not in by_year:
        raise SystemExit(f"Keine Sommerkarten für {args.jahr} gefunden.")
    treffer = (FILENAME_RE.match(fn) for fn in per_file)
    n_karten = sum(1 for m in treffer
                   if m and int(m.group(2)) == args.jahr
                   and int(m.group(3)) in SUMMER_MONTHS)

    rgb_map = by_year[args.jahr]
    temps, scale_rgb = compute_color_scale(rgb_map)
    if args.gemessen and args.ab is not None:
        keep = temps >= args.ab
        temps, scale_rgb = temps[keep], scale_rgb[keep]
    fehlend = sorted(set(range(int(temps.min()), int(temps.max()) + 1))
                     - {int(t) for t in temps})
    print(f"Sommerskala {args.jahr}: {len(temps)} Stützpunkte, "
          f"{int(temps.min())} bis {int(temps.max())} °C, "
          f"ohne Messung: {fehlend if fehlend else 'keine'}")

    if args.gemessen:
        t_fine = rgb_fine = None
        suffix = "_gemessen"
        bar_title = (f"Gemessene Farbskala (Medianfarbe je Grad aus {n_karten} "
                     f"Sommerkarten {args.jahr})")
    else:
        t_fine, rgb_fine, result = interpolierte_skala(rgb_map, t_start=args.ab)
        temps, scale_rgb = t_fine, rgb_fine
        suffix = ""
        bar_title = (f"Interpolierte Farbskala (Ausgleichskurve durch die "
                     f"Messwerte aus {n_karten} Sommerkarten {args.jahr})")

    if args.gemessen:
        # keine Bootstrap-Unsicherheit noetig: die Grafik zeigt nur Summe und L*
        result = analyze_perceptual_uniformity(temps, scale_rgb)

    print(f"  kumulativer ΔE00 gesamt: {result['cum_de00'][-1]:.1f}")
    i_max = int(np.argmax(result["L_star"]))
    print(f"  Helligkeit L*: {result['L_star'][0]:.1f} bei {temps[0]:.0f} °C, "
          f"Maximum {result['L_star'][i_max]:.1f} bei {temps[i_max]:.0f} °C, "
          f"{result['L_star'][-1]:.1f} bei {temps[-1]:.0f} °C")

    filename = f"sommer_gleichmaessigkeit_{args.jahr}{suffix}{ab_suffix}.png"
    plot_gleichmaessigkeit(args.jahr, bar_title, temps, scale_rgb, result,
                           OUTPUT_DIR, filename,
                           t_fine=t_fine, rgb_fine=rgb_fine)
    print(f"  {filename} geschrieben")


if __name__ == "__main__":
    main()
