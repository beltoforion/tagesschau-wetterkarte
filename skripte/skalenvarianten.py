"""Skalenvarianten: Bandpalette und Temperatur-Offset je Wetterkarte.

Die Tagesschau-Skala besteht aus einer festen Folge von Farbbaendern, die
die Redaktion als Ganzes in Temperaturrichtung verschiebt. Dieses Modul
clustert alle OCR-Messfarben zu dieser Bandpalette und schaetzt fuer jede
Karte, um wie viel Grad ihre Skala gegenueber der Referenzvariante
verschoben ist. dwd_tagesschau_vergleich.py und dwd_linear_vergleich.py
waehlen damit alle Karten aus, die dieselbe Skalenvariante verwenden wie
ein Ankerbild.

Die beiden Funktionen standen bis Commit e153cc0 in scale.py und wurden dort
in daec160 entfernt, obwohl die genannten Skripte sie weiter importieren.
Sie sind hier unveraendert wiederhergestellt.

Eingabe beider Funktionen ist die Messwert-Liste aus scale.build_samples().
"""
from collections import defaultdict
from typing import Dict, List, Tuple

import colour
import numpy as np


def cluster_palette(samples: List[dict], de_threshold: float = 5.0) -> np.ndarray:
    """Clustert alle Messfarben zur diskreten Bandpalette der Skala.

    Die Tagesschau-Skala besteht aus einer festen Sequenz von Farbbaendern,
    die als Ganzes in Temperaturrichtung verschoben wird. Agglomeratives
    Clustering (average linkage) ueber die paarweisen CIEDE2000-Distanzen
    fasst alle Messungen desselben Bandes zusammen; die Schwelle liegt
    deutlich ueber der Messstreuung (~1-3 dE00) und deutlich unter dem
    Abstand benachbarter Baender (~10+ dE00).

    Die Baender werden anschliessend entlang der Skala geordnet: In jedem
    Einzelbild ist die Bandfolge nach Temperatur sortiert eindeutig; die
    globale Ordnung ergibt sich als mittlerer normierter Rang ueber alle
    Bilder (Borda-Zaehlung).

    Args:
        samples: Messwert-Liste aus build_samples(); jedes Element erhaelt
            den Schluessel "band" (Index in Skalenreihenfolge).
        de_threshold: Cluster-Schwelle in dE00.

    Returns:
        (K, 3)-Array der Bandfarben (Median-RGB je Band) in
        Skalenreihenfolge (kalt -> warm).
    """
    from scipy.cluster.hierarchy import linkage, fcluster
    from scipy.spatial.distance import squareform

    lab = np.array([s["lab"] for s in samples])
    n = len(lab)

    dist = np.zeros((n, n))
    for i in range(n):
        dist[i] = colour.delta_E(np.broadcast_to(lab[i], lab.shape), lab, method="CIE 2000")
    dist = (dist + dist.T) / 2.0  # numerische Symmetrie

    Z = linkage(squareform(dist, checks=False), method="average")
    raw_labels = fcluster(Z, t=de_threshold, criterion="distance")

    # Bandreihenfolge per Borda-Zaehlung ueber die Einzelbilder
    ranks: Dict[int, List[float]] = defaultdict(list)
    files = sorted({s["file"] for s in samples})
    for fn in files:
        idx = [i for i, s in enumerate(samples) if s["file"] == fn]
        # Baender dieses Bildes nach mittlerer Temperatur sortieren
        band_temp: Dict[int, List[float]] = defaultdict(list)
        for i in idx:
            band_temp[raw_labels[i]].append(samples[i]["temp"])
        order = sorted(band_temp, key=lambda b: np.median(band_temp[b]))
        for r, b in enumerate(order):
            ranks[b].append(r / max(1, len(order) - 1))

    ordered = sorted(ranks, key=lambda b: np.mean(ranks[b]))
    band_index = {b: i for i, b in enumerate(ordered)}
    for s, lbl in zip(samples, raw_labels):
        s["band"] = band_index[int(lbl)]

    rgb = np.array([s["rgb"] for s in samples])
    bands = np.array([s["band"] for s in samples])
    return np.array([np.median(rgb[bands == k], axis=0) for k in range(len(ordered))])


def estimate_scale_offsets(samples: List[dict], n_iter: int = 10) -> Tuple[Dict[str, float], Dict[int, float]]:
    """Schaetzt je Bild die Temperatur-Verschiebung der Farbskala.

    Modell: Bild i verwendet die Referenzskala um delta_i Grad verschoben,
    d.h. Band b deckt dort die Temperaturen T_ref(b) + delta_i ab. Die
    Schaetzung erfolgt durch alternierende Median-Minimierung (robust
    gegen einzelne OCR-Fehlmessungen):

        T_ref(b)  = Median ueber alle Messungen von (T - delta_datei)
        delta_i   = Median ueber Bild i von (T - T_ref(band))

    Abschliessend werden die Offsets so zentriert, dass der haeufigste
    Offset bei 0 liegt (Referenzvariante).

    Args:
        samples: Messwert-Liste mit Bandzuordnung (aus cluster_palette()).
        n_iter: Anzahl Iterationen der alternierenden Minimierung.

    Returns:
        Tupel (offsets, t_ref): offsets als Dateiname -> Verschiebung in °C,
        t_ref als Band -> Referenztemperatur.
    """
    files = sorted({s["file"] for s in samples})
    delta = {fn: 0.0 for fn in files}

    for _ in range(n_iter):
        band_vals: Dict[int, List[float]] = defaultdict(list)
        for s in samples:
            band_vals[s["band"]].append(s["temp"] - delta[s["file"]])
        t_ref = {b: float(np.median(v)) for b, v in band_vals.items()}

        for fn in files:
            resid = [s["temp"] - t_ref[s["band"]] for s in samples if s["file"] == fn]
            delta[fn] = float(np.median(resid))

    # Zentrieren: haeufigster Offset (Modus auf 1-°C-Raster) wird zu 0
    vals = np.array(list(delta.values()))
    grid = np.round(vals)
    mode = float(np.bincount((grid - grid.min()).astype(int)).argmax() + grid.min())
    delta = {fn: v - mode for fn, v in delta.items()}
    t_ref = {b: v + mode for b, v in t_ref.items()}
    return delta, t_ref

