"""Flood susceptibility score. web/risk.js is the same model for the browser; tests compare the two."""
import json
from pathlib import Path

import numpy as np

MODEL = json.loads((Path(__file__).resolve().parent.parent / "web/shared/model.json").read_text())
FACTORS = [f["id"] for f in MODEL["factors"]]


def scenario(scenario_id):
    return next((s for s in MODEL["scenarios"] if s["id"] == scenario_id), None)


def score(values, params):
    """Score 0-100 per cell.

    weighted: each factor scores 1 at zero, 0.5 at its threshold and 0 at twice the
              threshold; the score is their weighted mean.
    all:      the share of factors at or below their threshold, so 100 means every one is.
    """
    active = [f for f in FACTORS if params["weight"].get(f, 0) > 0]
    if not active:
        return np.zeros(len(values["elevation"]))
    if params["method"] == "all":
        met = sum((values[f] <= params["threshold"][f]).astype(float) for f in active)
        return 100 * met / len(active)
    total = sum(params["weight"][f] for f in active)
    parts = sum(params["weight"][f] * np.clip(1 - values[f] / (2 * params["threshold"][f]), 0, 1) for f in active)
    return 100 * parts / total


def exposed(scores, params):
    """Cells counted as exposed: High or above, or every condition met under the 'all' method."""
    return scores >= (99.9 if params["method"] == "all" else MODEL["exposed_from"])
