"""Rule-based personalised insight cards. Every insight is derived from the patient's saved data — nothing is invented, and no
universal medical thresholds are applied (lab-provided reference ranges are used when the user attached them)."""
from __future__ import annotations

from datetime import date, timedelta

from .. import health_spec as hs

REFRESH_DAYS = {"clinical": 180, "hormonal": 180, "lifestyle": 30, "psychological": 90, "ultrasound": 365}


def upcoming(snap: dict) -> list[dict]:
    """Suggested data-refresh schedule at app-default cadences. Not clinical advice."""
    out = []
    for dom, days in REFRESH_DAYS.items():
        if dom == "ultrasound":
            dates = [snap["ultrasound"]["date"]] if snap["ultrasound"] else []
        elif dom == "clinical" or dom == "lifestyle":
            dates = [v["date"] for v in snap[dom].values()]
        else:
            dates = [v["date"] for v in snap[dom].values()]
        if not dates:
            out.append({"domain": dom, "status": "no data yet", "due": None, "overdue": True})
            continue
        last = date.fromisoformat(max(dates)); due = last + timedelta(days=days)
        out.append({"domain": dom, "status": f"last recorded {last.isoformat()}", "due": due.isoformat(), "overdue": due < date.today()})
    return out


def insights(snap: dict, comp: dict, latest_risk: dict | None, has_twin: bool) -> list[dict]:
    cards: list[dict] = []
    for dom, miss in comp["missing"].items():
        if miss and comp["per_domain"][dom] < 0.5:
            cards.append({"tone": "info", "title": f"Add {dom} data", "body": f"{len(miss)} expected {dom} inputs are missing, which limits what the model and Digital Twin can use.", "source": "completeness"})
    for k, v in snap["hormonal"].items():
        lo, hi = v.get("ref_low"), v.get("ref_high")
        if lo is not None and v["value"] < lo or hi is not None and v["value"] > hi:
            lab = hs.HORMONAL_ANALYTES.get(k, {}).get("label", k)
            side = "below" if (lo is not None and v["value"] < lo) else "above"
            cards.append({"tone": "attention", "title": f"{lab} is {side} the lab range you entered", "body": f"{v['value']} {v['unit']} on {v['date']} (lab range {lo}–{hi}). Please discuss with your clinician.", "source": "lab reference range"})
    for k, v in snap["psychological"].items():
        if v["band"] in ("moderate", "moderate", "moderately severe", "severe", "high"):
            cards.append({"tone": "support", "title": "Your wellbeing matters", "body": f"Your recent {k.upper()} screening score was in the '{v['band']}' range. This is a screening score, not a diagnosis. Talking with a healthcare professional or someone you trust can help.", "source": k})
    l = snap["lifestyle"]
    if "sleep_hours" in l and "sleep_efficiency" not in l:
        cards.append({"tone": "info", "title": "Add sleep efficiency", "body": "Sleep efficiency is used (with duration) to build the twin's sleep index.", "source": "lifestyle"})
    if latest_risk:
        cards.append({"tone": "info", "title": "Latest model estimate", "body": f"Demonstration/model-estimated value {latest_risk['score']:.2f} with {int(latest_risk['completeness']*100)}% input completeness. Use the XAI page to see what drove it.", "source": "risk"})
    else:
        cards.append({"tone": "info", "title": "Run your first assessment", "body": "Once clinical and hormonal data are saved you can run a risk assessment.", "source": "risk"})
    if latest_risk and not has_twin:
        cards.append({"tone": "info", "title": "Initialize your Digital Twin", "body": "Your saved data may be enough to build the 8-D hormonal twin state and run what-if simulations.", "source": "twin"})
    return cards[:6]
