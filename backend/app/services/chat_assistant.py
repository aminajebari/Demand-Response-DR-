"""Deterministic, rule-based customer assistant (no external AI service).

Intent detection uses ordered keyword rules (English + a few French words);
answers are filled with the customer's own data (profile, segment,
recommendations, tariff comparison). The same question for the same customer
always gives the same answer, which makes the assistant testable and
explainable. An LLM could be plugged in later, but the platform never depends
on one.
"""
from __future__ import annotations

import re

INTENTS: list[tuple[str, list[str]]] = [
    ("privacy", [r"\bprivacy\b", r"\bmy data\b", r"\bdonn[ée]es\b", r"\bpersonal data\b"]),
    ("what_is_dr", [r"what is (a )?demand response", r"what is dr\b", r"\bdemand response\b",
                    r"\beffacement\b", r"what does dr mean"]),
    ("washing", [r"washing", r"laundry", r"lave-linge", r"machine [àa] laver"]),
    ("dishwasher", [r"dish ?washer", r"lave-vaisselle"]),
    ("ev", [r"\bev\b", r"electric (car|vehicle)", r"\bcar\b", r"voiture", r"charg(e|ing) my"]),
    ("ac", [r"air[- ]?con", r"\bac\b", r"cooling", r"\bclim", r"thermostat"]),
    ("bill_high", [r"\bbill\b", r"facture", r"expensive", r"too (much|high)", r"why .*high"]),
    ("savings_shift", [r"how much .*sav", r"\bsav(e|ing|ings)\b", r"[ée]conom"]),
    ("reduce_peak", [r"\bpeak\b", r"pointe", r"reduce", r"r[ée]duire"]),
    ("tariff", [r"tariff", r"tarif", r"\btou\b", r"time[- ]of[- ]use", r"\bcpp\b", r"rebate", r"real[- ]time", r"price"]),
    ("profile", [r"profile", r"segment", r"what kind of", r"type of (consumer|customer)"]),
    ("best_time", [r"\bwhen\b", r"best time", r"quand"]),
    ("greeting", [r"^\s*(hi|hello|hey|bonjour|salut)\b"]),
]

SUGGESTIONS = [
    "Why is my electricity bill high?",
    "When should I use my washing machine?",
    "How can I reduce my peak consumption?",
    "What is Demand Response?",
    "How much could I save by shifting my consumption?",
]


def detect_intent(question: str) -> str:
    q = question.lower()
    for intent, patterns in INTENTS:
        if any(re.search(p, q) for p in patterns):
            return intent
    return "fallback"


def _find(recs: list[dict], rule: str) -> dict | None:
    return next((r for r in recs if r["rule"] == rule), None)


def answer(question: str, ctx: dict) -> dict:
    """ctx keys: customer, features, segment, recommendations (engine output), tariffs (optional)."""
    q = (question or "").strip()
    if not q:
        raise ValueError("The question is empty")
    if len(q) > 500:
        raise ValueError("The question is too long (max 500 characters)")
    intent = detect_intent(q)
    c, f = ctx["customer"], ctx["features"]
    reco = ctx["recommendations"]
    recs, summ = reco["recommendations"], reco["summary"]
    seg = ctx.get("segment") or "not yet segmented"
    peak_share = 100 * f.get("peak_kwh_share", 0)
    sources: list[str] = []

    if intent == "what_is_dr":
        text = ("Demand Response (DR) means adjusting *when* (or how much) electricity is used in response to a "
                "price signal or an incentive, so that the grid needs less capacity at its busiest hours. It can "
                "reduce peaks ('peak shaving'), fill low-demand periods ('valley filling') and smooth steep ramps. "
                "In this programme you only change habits — no new equipment is installed.")
        sources = ["IEA (2016), Re-powering Markets, ch. 6, pp.153-155"]
    elif intent == "bill_high":
        top = recs[0] if recs else None
        text = (f"Your average consumption is {f['daily_kwh']:.1f} kWh per day and {peak_share:.0f}% of it happens "
                f"in the peak hours 17:00-22:00, when a Time-of-Use price is highest. ")
        if f.get("baseload_kw", 0) > 0.4 and c.get("category") == "residential":
            text += f"Your always-on load is also high ({f['baseload_kw']:.2f} kW, day and night). "
        if top:
            text += f"The biggest lever for you: {top['title'].lower()} — {top['explanation']}"
    elif intent in {"washing", "dishwasher", "ev", "ac"}:
        rule = {"washing": "washing_machine_shift", "dishwasher": "dishwasher_delay",
                "ev": "ev_offpeak_charging", "ac": "ac_peak_moderation"}[intent]
        r = _find(recs, rule)
        declared = {"washing": c.get("has_washing_machine"), "dishwasher": c.get("has_dishwasher"),
                    "ev": c.get("has_ev"), "ac": c.get("has_ac")}[intent]
        if r:
            text = f"{r['action']} {r['explanation']}"
            if r["savings_month"] > 0:
                text += f" Estimated saving on a ToU tariff: about {r['savings_month']:.2f} EUR per month."
        elif declared:
            text = ("Your meter data does not show this appliance running during the peak hours, so there is "
                    "nothing to change: keep using it before 17:00 or after 22:00.")
        else:
            text = ("You have not declared this appliance. As a general rule, use high-power appliances before "
                    "17:00 or after 22:00, when demand is lower.")
    elif intent == "reduce_peak":
        if recs:
            lines = [f"• {r['title']} (≈ {r['peak_reduction_kw']:.2f} kW less in the peak)" for r in recs[:3]]
            text = (f"Your peak hours are 17:00-22:00. The most effective actions for your profile ('{seg}'):\n"
                    + "\n".join(lines)
                    + f"\nTogether: about {summ['peak_reduction_kw']:.2f} kW less during the peak window.")
        else:
            text = "Your consumption during peak hours is already low — thank you! Keep the same habits."
    elif intent == "savings_shift":
        text = (f"If you follow all your recommendations, about {summ['energy_shifted_kwh_month']:.0f} kWh per "
                f"month would be moved to cheaper hours and {summ['energy_avoided_kwh_month']:.0f} kWh avoided. "
                f"On a Time-of-Use tariff this is worth about {summ['savings_month']:.2f} EUR per month. "
                "Note: shifting does not reduce the energy you use, it only moves it; on a flat tariff shifting "
                "alone would not change your bill.")
        tariffs = ctx.get("tariffs")
        if tariffs:
            best = min(tariffs, key=lambda t: t["bill_after"])
            text += f" With your current habits plus a moderate response, the cheapest option would be {best['name']}."
    elif intent == "tariff":
        tariffs = ctx.get("tariffs")
        if tariffs:
            rows = sorted(tariffs, key=lambda t: t["bill_after"])
            text = "Estimated bill for the simulated month, with a moderate response to each price signal:\n" + "\n".join(
                f"• {t['name']}: {t['bill_after']:.2f} EUR" for t in rows) + (
                "\nPrices are illustrative, not official tariffs. Compare them in the Tariffs tab.")
        else:
            text = "Open the 'Tariffs' tab of your portal to compare flat, ToU, CPP, PTR and real-time prices."
        sources = ["IEA (2016), Re-powering Markets, section 6.3, pp.167-170"]
    elif intent == "profile":
        text = (f"You belong to the segment '{seg}'. You use {f['daily_kwh']:.1f} kWh/day on average, "
                f"{peak_share:.0f}% during 17:00-22:00, with a peak of {f['max_kw']:.1f} kW. "
                f"Your estimated flexible load in the peak is {f['flex_kw']:.2f} kW.")
    elif intent == "best_time":
        text = ("The best hours for flexible appliances are after 22:00 and before 07:00 (off-peak). "
                "Avoid 17:00-22:00, when the grid is most loaded.")
    elif intent == "privacy":
        text = ("Only your hourly meter readings, your customer category and the appliances you declared are "
                "used, under a pseudonymous ID. You chose to take part (opt-in) and can withdraw at any time. "
                "No name, address or payment data is stored in this platform.")
        sources = ["IEA (2016), Re-powering Markets, p.158 (privacy, opt-in)"]
    elif intent == "greeting":
        text = "Hello! I can explain your consumption, your recommendations and the tariff options. Ask me anything."
    else:
        text = ("Sorry, I did not understand. I can answer questions about your bill, your peak consumption, "
                "your appliances, tariffs and Demand Response.")
    return {"intent": intent, "answer": text, "sources": sources, "suggestions": SUGGESTIONS,
            "assistant": "rule-based (deterministic, no external AI service)"}
