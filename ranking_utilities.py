import pandas as pd
import numpy as np
from functools import reduce
from typing import Dict, List

JOIN_KEY = "file"

# --- 2) Utilities ---
def clean_df(df: pd.DataFrame) -> pd.DataFrame:
    """Remove duplicated column names inside a single DF."""
    return df.loc[:, ~df.columns.duplicated()]

def safe_merge(left: pd.DataFrame, right: pd.DataFrame, on=JOIN_KEY, how="outer") -> pd.DataFrame:
    """Merge keeping existing columns from 'left' if names overlap."""
    overlap = [c for c in right.columns if c in left.columns and c != on]
    right_pruned = right.drop(columns=overlap)
    return left.merge(right_pruned, on=on, how=how)

def first_available_series(df: pd.DataFrame, candidates) -> pd.Series:
    """Return the first existing column among 'candidates'; NaN series if none exist."""
    if isinstance(candidates, str):
        candidates = [candidates]
    for c in candidates:
        if c in df.columns:
            return df[c]
    # default: NaN series with right index
    return pd.Series(np.nan, index=df.index)

def assign_features(df: pd.DataFrame, feature_map: dict, *, strict: bool=False, verbose: bool=False) -> pd.DataFrame:
    """
    Create/overwrite semantic columns using the first available source in 'feature_map'.
    - strict=True  -> raise KeyError if a target has no available source.
    - verbose=True -> print a compact warning list of missing sources.
    """
    missing = []
    out = df.copy()
    for target, candidates in feature_map.items():
        s = first_available_series(out, candidates)
        if s.isna().all() and strict:
            raise KeyError(f"Non trovata alcuna colonna per '{target}' tra {candidates}.")
        out[target] = s
        if s.isna().all():
            missing.append((target, list(candidates if isinstance(candidates, (list, tuple)) else [candidates])))
    if verbose and missing:
        print("⚠️  Feature non assegnate (nessuna colonna sorgente trovata):")
        for target, candidates in missing:
            print(f" - {target}: cercate {candidates}")
    return out

import re
import os

# Estrai titolo e artista dal nome file
def estrai_canzone_artista(filename):
    # togli l'estensione .wav o simili
    base = os.path.splitext(filename)[0].strip()
    # dividi sul trattino "-" (titolo - artista)
    parts = [p.strip() for p in re.split(r"\s*-\s*", base)]
    if len(parts) >= 2:
        titolo = parts[0]
        artista = parts[-1]
    else:
        titolo, artista = base, None
    return titolo, artista

import unicodedata

# --- 1) Funzioni per creare ID stabile (casefold, senza accenti/punteggiatura) ---
def _strip_accents(s: str) -> str:
    if pd.isna(s):
        return ""
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s

def _clean_token(s: str) -> str:
    s = _strip_accents(s).casefold().strip()
    s = re.sub(r"[^\w\s]+", " ", s)    # rimuove punteggiatura
    s = re.sub(r"\s+", " ", s).strip() # normalizza spazi
    return s

def make_song_id(artist: str, title: str) -> str:
    return f"{_clean_token(artist)}::{_clean_token(title)}"

import matplotlib.pyplot as plt

# ---------------------------
# 6) Radar chart
# ---------------------------

# --- Funzione radar con numeri visibili ---

# --- Mapping: TECH -> MARKETING ---
TECH_TO_MARKETING = {
    "RMS": "Energia_Sonora",
    "DRI": "Dinamica_Musicale",
    "RVI": "Stabilita_Volume",
    "ZCR": "Frammentazione_Suono",
    "TNI": "Rumorosita_Tonale",
    "ZCR_std": "Variabilita_Timbrica",
    "Brightness": "Brillantezza_Suono",
    "Spectral_Spread": "Ampiezza_Sonora",
    "Sharpness": "Nitidezza_Suono",
}

# --- Ordine FEATURES ---
FEATURES_TECH = ["RMS","DRI","RVI","ZCR","TNI","ZCR_std","Brightness","Spectral_Spread","Sharpness"]
FEATURES_MARKETING = [TECH_TO_MARKETING[k] for k in FEATURES_TECH]  # etichette del grafico

def plot_radar(
    profiles: dict,
    title: str = "RDS Radar",
    feature_order=FEATURES_MARKETING,
    linewidth: float = 2.0,
):
    """
    Disegna un radar chart unico con etichette marketing e valori numerici.
    profiles: dict {label -> {feature(=marketing) -> value in [0,1]}}
    """
    labels = feature_order
    N = len(labels)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False)
    angles = np.concatenate([angles, [angles[0]]])

    fig = plt.figure(figsize=(8, 8))
    ax = plt.subplot(111, polar=True)
    ax.set_title(title, fontsize=13, pad=20)
    ax.set_ylim(0, 1)

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_yticks(np.linspace(0, 1, 6))
    ax.set_yticklabels([f"{y:.1f}" for y in np.linspace(0, 1, 6)], fontsize=8, color="gray")
    ax.grid(True, which="both", axis="both", alpha=0.3)

    for name, prof in profiles.items():
        values = [prof.get(f, np.nan) for f in labels]
        values = np.array(values, dtype=float)
        values = np.where(np.isfinite(values), values, 0.5)
        values = np.concatenate([values, [values[0]]])  # chiusura poligono

        ax.plot(angles, values, linewidth=linewidth, label=name)
        ax.fill(angles, values, alpha=0.10)

        # --- Mostra valori numerici su ciascun asse ---
        for angle, value, label in zip(angles, values, labels):
            if np.isfinite(value):
                ax.text(
                    angle, value + 0.05, f"{value:.2f}",
                    fontsize=9, ha="center", va="center",
                    color="black"
                )

    ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.10))
    plt.tight_layout()
    plt.show()

# --- Profilo target RDS fisso ---
target_RDS = {
    "RMS": 0.75,
    "DRI": 0.45,
    "RVI": 0.55,
    "ZCR": 0.65,
    "TNI": 0.50,
    "ZCR_std": 0.60,
    "Brightness": 0.85,
    "Spectral_Spread": 0.70,
    "Sharpness": 0.80
}

# --- Mapping: TECH -> MARKETING ---
TECH_TO_MARKETING = {
    "RMS": "Energia_Sonora",
    "DRI": "Dinamica_Musicale",
    "RVI": "Stabilita_Volume",
    "ZCR": "Frammentazione_Suono",
    "TNI": "Rumorosita_Tonale",
    "ZCR_std": "Variabilita_Timbrica",
    "Brightness": "Brillantezza_Suono",
    "Spectral_Spread": "Ampiezza_Sonora",
    "Sharpness": "Nitidezza_Suono",
}

# --- Ordine FEATURES ---
FEATURES_TECH = ["RMS","DRI","RVI","ZCR","TNI","ZCR_std","Brightness","Spectral_Spread","Sharpness"]
FEATURES_MARKETING = [TECH_TO_MARKETING[k] for k in FEATURES_TECH]  # etichette del grafico

# --- Conversione: tecnico -> marketing ---
target_RDS_marketing = {TECH_TO_MARKETING[k]: v for k, v in target_RDS.items() if k in TECH_TO_MARKETING}

# --- Plot finale ---
plot_radar(
    profiles={"RDS Target (Fisso)": target_RDS_marketing},
    title="Profilo Utente Medio RDS (Target Fisso)",
    feature_order=FEATURES_MARKETING
)

# ---------- Utility ----------
def validate_required_cols(df: pd.DataFrame, required_cols: List[str]) -> None:
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Mancano colonne nel file Excel: {missing}")

def normalize_weights(weights: Dict[str, float], feature_order: List[str]) -> np.ndarray:
    w = np.array([float(weights[f]) for f in feature_order], dtype=float)
    s = w.sum()
    if s <= 0:
        raise ValueError("La somma dei pesi deve essere > 0.")
    return w / s

def check_target(target: Dict[str, float], feature_order: List[str]) -> np.ndarray:
    # presenza e range [0,1]
    missing = [f for f in feature_order if f not in target]
    if missing:
        raise KeyError(f"Mancano target per queste feature: {missing}")
    t = np.array([float(target[f]) for f in feature_order], dtype=float)
    if np.any((t < 0) | (t > 1)):
        bad = {feature_order[i]: t[i] for i in np.where((t < 0) | (t > 1))[0]}
        raise AssertionError(f"Target fuori da [0,1] per: {bad}")
    return t

def normalize_features(
    df: pd.DataFrame,
    cols: List[str],
    method: str = "quantile",
    q_low: float = 0.01,
    q_high: float = 0.99,
    constant_fill: float = 0.5,
) -> pd.DataFrame:
    """
    Restituisce una copia con le colonne 'cols' normalizzate in [0,1] secondo 'method'.
    - 'quantile': clip ai quantili e min-max sul segmento clippato (robusto agli outlier).
    - 'minmax':   min-max classico.
    - 'robust':   (x - p25)/(p75 - p25) clippando [0,1]; se IQR=0 ⇒ constant_fill.
    """
    out = df.copy()
    for c in cols:
        x = pd.to_numeric(out[c], errors="coerce").astype(float)
        if method == "minmax":
            xmin, xmax = x.min(skipna=True), x.max(skipna=True)
            if np.isfinite(xmin) and np.isfinite(xmax) and not np.isclose(xmin, xmax):
                out[c] = (x - xmin) / (xmax - xmin)
            else:
                out[c] = constant_fill

        elif method == "quantile":
            ql, qh = x.quantile(q_low), x.quantile(q_high)
            # se i quantili collassano, fallback a min-max
            if not np.isfinite(ql) or not np.isfinite(qh) or np.isclose(ql, qh):
                xmin, xmax = x.min(skipna=True), x.max(skipna=True)
                if np.isfinite(xmin) and np.isfinite(xmax) and not np.isclose(xmin, xmax):
                    out[c] = (x - xmin) / (xmax - xmin)
                else:
                    out[c] = constant_fill
            else:
                xc = x.clip(ql, qh)
                out[c] = (xc - ql) / (qh - ql)

        elif method == "robust":
            p25, p75 = x.quantile(0.25), x.quantile(0.75)
            iqr = p75 - p25
            if np.isfinite(iqr) and not np.isclose(iqr, 0.0):
                out[c] = ((x - p25) / iqr).clip(0, 1)
            else:
                out[c] = constant_fill

        else:
            raise ValueError(f"Metodo di normalizzazione non riconosciuto: {method}")

        # assicurazione finale in [0,1]
        out[c] = out[c].clip(0, 1)
    return out

def rds_distance_weighted(vals: np.ndarray, target_vec: np.ndarray, weights_vec: np.ndarray) -> np.ndarray:
    """
    Distanza euclidea pesata per tutte le righe:
    d_i = sqrt( sum_j w_j * (x_ij - t_j)^2 )
    """
    diff = vals - target_vec  # broadcasting (n_rows x n_feat) - (n_feat,)
    diff2 = (diff ** 2) * weights_vec  # pesi per-colonna
    d = np.sqrt(diff2.sum(axis=1))
    return d

# For Burnout

# Etichette di rischio
def label_risk(x: float) -> str:
    if x < 0.30:
        return "Fresco (verde)"
    elif x < 0.60:
        return "In calo (giallo)"
    else:
        return "A rischio burnout (rosso)"

def burnout_risk_profile(song_vals: dict, weights_burnout: dict, features: list) -> np.ndarray:
    vals = np.array([song_vals.get(f, 0.5) for f in features], float)
    w = np.array([weights_burnout.get(f, 0.0) for f in features], float)
    contrib = np.where(w >= 0, vals, 1.0 - vals)
    contrib_weighted = contrib * np.abs(w)
    s = np.sum(np.abs(w))
    return contrib_weighted / s if s > 0 else np.full_like(contrib_weighted, 0.5)

# ---------- Utility per filename ----------
def sanitize_filename(s: str) -> str:
    s = str(s)
    s = s.strip()
    s = re.sub(r"[^\w\-\.\s]", "", s, flags=re.UNICODE)  # rimuovi caratteri problematici
    s = re.sub(r"\s+", "_", s)  # spazi -> underscore
    return s[:120]  # limita lunghezza

LABELS_MAP = {
    "RMS": "Energia\nSonora",
    "DRI": "Dinamica\nMusicale",
    "RVI": "Stabilità\ndel Volume",
    "ZCR": "Frammentazione\ndel Suono",
    "TNI": "Rumorosità\nTonale",
    "ZCR_std": "Variabilità\nTimbrica",
    "Brightness": "Brillantezza\ndel Suono",
    "Spectral_Spread": "Ampiezza\nSonora",
    "Sharpness": "Nitidezza\nSonora",
}

FEATURES2 = list(TECH_TO_MARKETING.values())

# ---------- Funzione radar singolo ----------
def plot_radar_song_vs_target(song_profile, target_profile, features_order,
                              title, subtitle, score_text, save_path,
                              LABELS_MAP, figsize=(8.5, 8.5), dpi=170):


    # Etichette convertite in marketing con wrap
    labels_tech = list(features_order)
    labels = [LABELS_MAP.get(f, f) for f in labels_tech]

    N = len(labels)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False)
    angles = np.concatenate([angles, [angles[0]]])

    # valori
    vals_song = np.array([song_profile.get(f, 0.5) for f in labels_tech], dtype=float)
    vals_target = np.array([target_profile.get(f, 0.5) for f in labels_tech], dtype=float)
    vals_song = np.concatenate([vals_song, [vals_song[0]]])
    vals_target = np.concatenate([vals_target, [vals_target[0]]])

    fig = plt.figure(figsize=figsize)
    ax = plt.subplot(111, polar=True)

    # Titolo “pulito” con padding maggiore
    ax.set_title(title, pad=24, fontsize=14, fontweight="bold")

    # Tick angolari con label marketing (più piccole)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels, fontsize=9)
    # niente etichette radiali
    ax.set_yticklabels([])
    # griglia più leggera
    ax.grid(alpha=0.25, linewidth=0.8)

    # Disegno profili
    # (non imposto colori fissi: matplotlib sceglie automaticamente)
    target_line, = ax.plot(angles, vals_target, linewidth=2.4, linestyle="--", label="RDS Target")
    ax.fill(angles, vals_target, alpha=0.08)

    song_line, = ax.plot(angles, vals_song, linewidth=2.4, label="Song")
    ax.fill(angles, vals_song, alpha=0.12)

    # Sottotitolo (in alto a sinistra) e Score (box in alto a destra)
    ax.text(0.02, 1.10, subtitle,
            transform=ax.transAxes, ha="left", va="center",
            fontsize=10, bbox=dict(facecolor="white", alpha=0.7, edgecolor="none", pad=4))

    ax.text(0.98, 1.10, score_text,
            transform=ax.transAxes, ha="right", va="center",
            fontsize=11, fontweight="bold",
            bbox=dict(facecolor="white", alpha=0.9, edgecolor="none", pad=4))

    # Legenda esterna per evitare overlap
    ax.legend(loc="center left", bbox_to_anchor=(1.18, 0.5), fontsize=9, frameon=False)

    fig.subplots_adjust(top=0.88, bottom=0.05, left=0.05, right=0.95)
    # salva
    import os
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    plt.savefig(save_path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)


def plot_burnout_radar_clean(song_row, features, weights_burnout, out_path=None, figsize=(7.5,7.5), dpi=170):
    song_vals = {f: float(song_row[f]) for f in features}
    risk_vec = burnout_risk_profile(song_vals, weights_burnout, features)
    burnout_val = float(song_row["Burnout_Index"])
    fit = float(song_row["RDS_Fit_Score"])
    title = f"{song_row.get('Canzone','Song')} — {song_row.get('Artista','')}"

    fig = plt.figure(figsize=figsize)
    ax = plt.subplot(111, polar=True)

    # Radar setup
    labels_tech = list(features)
    labels = [LABELS_MAP.get(f, f) for f in labels_tech]
    N = len(labels)
    ang = np.linspace(0, 2*np.pi, N, endpoint=False)
    ang = np.concatenate([ang, [ang[0]]])

    vals = np.concatenate([risk_vec, [risk_vec[0]]])
    bold_mask = [weights_burnout.get(f,0)>0 for f in labels_tech]
    styled = [ (r"$\bf{"+lab.replace("\n", r"\ ")+"}$") if b else lab for lab,b in zip(labels,bold_mask) ]

    ax.set_title(f"Burnout Radar — {title}", pad=28, fontsize=13, fontweight="bold")
    ax.set_xticks(ang[:-1])
    ax.set_xticklabels(styled, fontsize=9)
    ax.set_yticklabels([])
    ax.grid(alpha=0.25, linewidth=0.8)

    # Disegno poligono
    ax.plot(ang, vals, linewidth=2.6, color="tab:blue")
    ax.fill(ang, vals, alpha=0.2, color="tab:blue")

    # Testo in alto con valori sintetici
    ax.text(0.5, 1.08,
            f"Burnout Index: {burnout_val:.2f}   |   RDS Fit: {fit:.2f}",
            transform=ax.transAxes, ha="center", va="center",
            fontsize=10, fontweight="bold")

    fig.subplots_adjust(top=0.88, bottom=0.06, left=0.06, right=0.95)

    if out_path:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        plt.savefig(out_path, dpi=dpi, bbox_inches="tight")
    plt.show()
    plt.close(fig)

# --- Funzione utilità per min-max safe ---
def _minmax_safe(x, fill=0.5):
    x = np.asarray(x, float)
    xmin, xmax = np.nanmin(x), np.nanmax(x)
    if np.isfinite(xmin) and np.isfinite(xmax) and not np.isclose(xmin, xmax):
        return (x - xmin) / (xmax - xmin)
    return np.full_like(x, fill)

from matplotlib.colors import LinearSegmentedColormap

# ---------- Pesi di Burnout (positivi = aumentano rischio; negativi = proteggono) ----------
DEFAULT_WEIGHTS_BURNOUT = {
    # Energia e volume
    "RMS": 0.10,               # troppa energia costante → affatica nel tempo
    "DRI": -0.20,              # alta dinamica protegge dal burnout (peso negativo)
    "RVI": 0.10,               # volume troppo stabile = monotonia

    # Texture e rumore
    "ZCR": 0.08,               # suono percussivo / tagliente accelera la fatica
    "TNI": 0.10,               # rumorosità tonale → rischio burnout
    "ZCR_std": -0.12,          # varietà timbrica → rallenta burnout (peso negativo)

    # Timbro e brillantezza
    "Brightness": 0.18,        # brillantezza elevata → affatica prima
    "Spectral_Spread": -0.10,  # ampiezza/ricchezza sonora → riduce burnout
    "Sharpness": 0.16          # suono molto nitido/tagliente → rischio burnout
}

# ---------- Utility per filename ----------
def sanitize_filename(s: str) -> str:
    s = str(s).strip()
    s = re.sub(r"[^\w\-\.\s]", "", s, flags=re.UNICODE)
    s = re.sub(r"\s+", "_", s)
    return s[:120]

# ---------- Radar + barra burnout ----------
def plot_radar_song_vs_target_burnout(
    song_profile: dict,
    target_profile: dict,
    features_order: list,
    title: str,
    subtitle: str,
    fit_text: str,
    burnout_value: float,
    burnout_label: str,
    save_path: str,
    figsize=(8.5, 8.5),
    dpi=170
):
    import numpy as np
    import matplotlib.pyplot as plt

    # ---- Setup figure: radar + barra burnout in alto ----
    fig = plt.figure(figsize=figsize)
    # area radar
    ax = plt.subplot(111, polar=True)
    # piccola axes sopra per la barra burnout
    ax_bar = fig.add_axes([0.15, 0.90, 0.70, 0.05])  # [left, bottom, width, height]

    # ---- Radar ----
    labels_tech = list(features_order)
    labels = [LABELS_MAP.get(f, f) for f in labels_tech]

    N = len(labels)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False)
    angles = np.concatenate([angles, [angles[0]]])

    vals_song = np.array([song_profile.get(f, 0.5) for f in labels_tech], dtype=float)
    vals_target = np.array([target_profile.get(f, 0.5) for f in labels_tech], dtype=float)
    vals_song = np.concatenate([vals_song, [vals_song[0]]])
    vals_target = np.concatenate([vals_target, [vals_target[0]]])

    # Titolo principale (più spazio verso l'alto)
    ax.set_title(title, pad=26, fontsize=13, fontweight="bold")

    # Tick/labels
    ax.set_xticks(angles[:-1])

    # Etichette: in grassetto le feature che AUMENTANO burnout (peso > 0)
    labels_bold_mask = [DEFAULT_WEIGHTS_BURNOUT.get(f, 0) > 0 for f in labels_tech]
    styled_labels = []
    for lab, is_bold in zip(labels, labels_bold_mask):
        if is_bold:
            styled_labels.append(r"$\bf{" + lab.replace("\n", r"\ ") + "}$")
        else:
            styled_labels.append(lab)
    ax.set_xticklabels(styled_labels, fontsize=9)

    ax.set_yticklabels([])
    ax.grid(alpha=0.25, linewidth=0.8)

    # Disegno profili (lasciamo i colori default di matplotlib)
    target_line, = ax.plot(angles, vals_target, linewidth=2.4, linestyle="--", label="RDS Target")
    ax.fill(angles, vals_target, alpha=0.08)

    song_line, = ax.plot(angles, vals_song, linewidth=2.4, label="Song")
    ax.fill(angles, vals_song, alpha=0.12)

    # Sottotitolo a sinistra
    ax.text(0.02, 1.10, subtitle,
            transform=ax.transAxes, ha="left", va="center",
            fontsize=10, bbox=dict(facecolor="white", alpha=0.75, edgecolor="none", pad=4))

    # Box con Fit score a destra
    ax.text(0.98, 1.10, fit_text,
            transform=ax.transAxes, ha="right", va="center",
            fontsize=10, fontweight="bold",
            bbox=dict(facecolor="white", alpha=0.9, edgecolor="none", pad=4))

    # ---- Barra "termometro" del Burnout in alto ----
    # Gradiente semplice verde→giallo→rosso
    cmap = LinearSegmentedColormap.from_list("burnout_cmap", [(0, "green"), (0.5, "gold"), (1, "red")])
    ax_bar.set_xlim(0, 1)
    ax_bar.set_ylim(0, 1)
    # sfondo gradiente
    grad = np.linspace(0, 1, 256).reshape(1, -1)
    ax_bar.imshow(grad, extent=[0, 1, 0, 1], aspect="auto", cmap=cmap)
    # valore burnout come marker
    ax_bar.plot([burnout_value, burnout_value], [0, 1], linewidth=4)
    ax_bar.set_yticks([])
    ax_bar.set_xticks([0, 0.5, 1.0])
    ax_bar.set_xticklabels(["0", "0.5", "1"])
    ax_bar.set_title(f"Burnout Index: {burnout_value:.2f} — {burnout_label}", fontsize=10, pad=2)

    # Big number (al centro in alto del radar)
    ax.text(0.50, 1.02, f"Burnout {burnout_value:.2f}",
            transform=ax.transAxes, ha="center", va="bottom",
            fontsize=16, fontweight="bold")

    # Legenda esterna
    ax.legend(loc="center left", bbox_to_anchor=(1.18, 0.5), fontsize=9, frameon=False)

    fig.subplots_adjust(top=0.88, bottom=0.05, left=0.05, right=0.95)
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    plt.savefig(save_path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)