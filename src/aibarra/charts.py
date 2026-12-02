"""Static charts for the methods notebook (the site gets its own interactive versions)."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

# Reference palette (dataviz skill): diverging blue <-> red, text inks, light surface.
POS, NEG = "#257de0", "#ec4647"
POS_LIGHT, NEG_LIGHT = "#b6d5f8", "#f7c1c1"
INK, INK_2, GRID = "#191919", "#666666", "#e6e6e6"


SERIES = ["#257de0", "#f47230", "#00b894"]   # categorical slots 1-3, fixed order


def rolling_lines(roll: pd.DataFrame, groups: list[str], title: str, subtitle: str = "", ax=None):
    """Rolling AI beta for up to three groups, 95% bands, direct labels at line ends."""
    assert len(groups) <= 3, "three series max (all-pairs palette cap)"
    ax = ax or plt.subplots(figsize=(8.5, 4.2))[1]
    for color, g in zip(SERIES, groups):
        x = roll[roll["group"] == g].sort_values("end")
        ax.fill_between(x["end"], x["beta"] - 1.96 * x["se"], x["beta"] + 1.96 * x["se"],
                        color=color, alpha=0.12, lw=0)
        ax.plot(x["end"], x["beta"], color=color, lw=2, label=g.split(":", 1)[1])
        ax.annotate(g.split(":", 1)[1], (x["end"].iloc[-1], x["beta"].iloc[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=8, color=INK)
    ax.axhline(0, color=INK_2, lw=0.8)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK_2, labelsize=8)
    ax.set_ylabel("AI beta (95% band)", fontsize=8.5, color=INK_2)
    ax.set_title(title + (f"\n{subtitle}" if subtitle else ""), loc="left", fontsize=10.5, color=INK)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left")
    return ax


def ranked_betas(res: pd.DataFrame, title: str, subtitle: str = "", ax=None):
    """Ranked horizontal bars of AI beta with 95% HAC intervals.
    Solid = passes BH-FDR in family; light = does not; hatched = flagged (outside family)."""
    d = res[res["group"].str.startswith("IG:")].sort_values("beta_AI").reset_index(drop=True)
    labels = d["group"].str[3:]
    ax = ax or plt.subplots(figsize=(8.5, 0.34 * len(d) + 1.2))[1]
    for i, row in d.iterrows():
        pos = row["beta_AI"] >= 0
        strong = bool(row["fdr_pass"])
        color = (POS if pos else NEG) if strong else (POS_LIGHT if pos else NEG_LIGHT)
        ax.barh(i, row["beta_AI"], height=0.62, color=color, edgecolor="white", linewidth=1,
                hatch="////" if row["flagged"] else None)
        ci = 1.96 * row["se_AI"]
        ax.plot([row["beta_AI"] - ci, row["beta_AI"] + ci], [i, i], color=INK_2, lw=1)
    ax.set_yticks(range(len(d)), labels, fontsize=8.5, color=INK)
    ax.axvline(0, color=INK_2, lw=0.8)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="x", colors=INK_2, labelsize=8)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("AI beta (group excess return per unit of orthogonalized AI factor), 95% CI",
                  fontsize=8.5, color=INK_2)
    ax.set_title(title + (f"\n{subtitle}" if subtitle else ""), loc="left", fontsize=10.5,
                 color=INK, x=-0.45)
    ax.legend(handles=[
        Patch(color=POS, label="Positive, passes FDR"), Patch(color=NEG, label="Negative, passes FDR"),
        Patch(color=POS_LIGHT, label="Not significant after FDR"),
        Patch(facecolor="white", edgecolor=INK_2, hatch="////", label="Flagged (outside FDR family)"),
    ], fontsize=7.5, frameon=False, loc="lower right")
    return ax
