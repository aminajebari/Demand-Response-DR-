"""Build deliverables/01_DR_Project_Presentation.pptx (python-pptx).

Uses the application screenshots (docs/screenshots) and figures
(docs/diagrams/figures) – run capture_screenshots.py and make_figures.py first.
PDF export: scripts/build_deliverables/export_pptx_pdf.ps1 (PowerPoint).
"""
from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
FIG = ROOT / "docs" / "diagrams" / "figures"
SHOT = ROOT / "docs" / "screenshots"
PIPE = ROOT / "data" / "generated" / "pipeline_outputs"
OUT = ROOT / "deliverables" / "01_DR_Project_Presentation.pptx"

NAVY = RGBColor(0x0F, 0x27, 0x47)
BLUE = RGBColor(0x25, 0x7D, 0xE0)
GREEN = RGBColor(0x00, 0x8A, 0x17)
ORANGE = RGBColor(0xC2, 0x41, 0x0C)
GREY = RGBColor(0x64, 0x74, 0x8B)
INK = RGBColor(0x1E, 0x29, 0x3B)
LIGHT = RGBColor(0xF5, 0xF7, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Segoe UI"
TEAM = ["Amina Jebari", "Fedi Hadj Taieb", "Hend Zouch", "Khalifa Bouneb", "Mohsen Lhouja"]

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
W, H = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]
SLIDE_NO = [0]


def text(slide, x, y, w, h, content, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         font=FONT):
    """content: str or list of str / (str, dict) paragraphs. Leading '• ' makes a bullet."""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    items = content if isinstance(content, list) else [content]
    for i, item in enumerate(items):
        opts = {}
        if isinstance(item, tuple):
            item, opts = item
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = opts.get("align", align)
        p.space_after = Pt(opts.get("space", 6))
        r = p.add_run()
        r.text = item
        f = r.font
        f.name, f.size = font, Pt(opts.get("size", size))
        f.bold = opts.get("bold", bold)
        f.italic = opts.get("italic", False)
        f.color.rgb = opts.get("color", color)
    return tb


def rect(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, x, y, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
    s.shadow.inherit = False
    return s


def picture(slide, path, x, y, w=None, h=None, border=False):
    pic = slide.shapes.add_picture(str(path), x, y, w, h)
    if border:
        pic.line.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)
        pic.line.width = Pt(0.75)
    return pic


CROPS = {  # screenshot regions (pixels of the 1440 x 1800 captures): x0, y0, x1, y1
    "analytics": ("02_analytics.png", (285, 175, 1410, 575)),
    "display": ("07_portal_display.png", (285, 255, 1090, 825)),
    "chat": ("09_portal_chat.png", (285, 255, 1410, 575)),
    "campaign": ("05_campaigns.png", (735, 200, 1410, 820)),
    "reco": ("04_recommendations.png", (700, 545, 1390, 890)),
}


def shot(name: str) -> Path:
    """Crop a screenshot region to docs/diagrams/figures/shot_<name>.png (aspect preserved)."""
    import matplotlib.image as mpimg

    file, (x0, y0, x1, y1) = CROPS[name]
    img = mpimg.imread(SHOT / file)
    out = FIG / f"shot_{name}.png"
    mpimg.imsave(out, img[y0:y1, x0:x1])
    return out


def new_slide(title, kicker=None, notes=None):
    s = prs.slides.add_slide(BLANK)
    SLIDE_NO[0] += 1
    rect(s, 0, 0, W, Inches(0.12), NAVY)
    if kicker:
        text(s, Inches(0.6), Inches(0.35), Inches(10), Inches(0.35), kicker.upper(), 11, GREEN, True)
    text(s, Inches(0.6), Inches(0.62), Inches(12.1), Inches(0.8), title, 28, NAVY, True)
    text(s, Inches(0.6), H - Inches(0.45), Inches(9), Inches(0.3),
         "Proj1 – Demand Response · GridFlex DR · synthetic data, illustrative prices", 9, GREY)
    text(s, W - Inches(1.2), H - Inches(0.45), Inches(0.6), Inches(0.3), str(SLIDE_NO[0]), 9, GREY, align=PP_ALIGN.RIGHT)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def bullets(slide, x, y, w, h, items, size=16):
    text(slide, x, y, w, h, [f"• {i}" if not isinstance(i, tuple) else (f"• {i[0]}", i[1]) for i in items], size)


def card(slide, x, y, w, h, title, body, accent=BLUE, size=13):
    rect(slide, x, y, w, h, LIGHT, RGBColor(0xE2, 0xE8, 0xF0))
    rect(slide, x, y, Inches(0.07), h, accent)
    text(slide, x + Inches(0.2), y + Inches(0.12), w - Inches(0.3), Inches(0.4), title, 15, NAVY, True)
    text(slide, x + Inches(0.2), y + Inches(0.55), w - Inches(0.3), h - Inches(0.6), body, size)


def kpi(slide, x, y, w, value, label, color=NAVY):
    rect(slide, x, y, w, Inches(1.25), WHITE, RGBColor(0xE2, 0xE8, 0xF0))
    text(slide, x + Inches(0.15), y + Inches(0.1), w - Inches(0.3), Inches(0.6), value, 26, color, True)
    text(slide, x + Inches(0.15), y + Inches(0.72), w - Inches(0.3), Inches(0.5), label, 11, GREY)


def source(slide, s):
    text(slide, Inches(0.6), H - Inches(0.8), Inches(12), Inches(0.3), s, 9, GREY)


summary = json.loads((PIPE / "summary.json").read_text())
camp = summary["campaign"]

# 1 ── Title ──────────────────────────────────────────────────────────────────
s = prs.slides.add_slide(BLANK)
SLIDE_NO[0] += 1
rect(s, 0, 0, W, H, NAVY)
rect(s, Inches(0.8), Inches(2.1), Inches(1.2), Inches(0.08), RGBColor(0x34, 0xD3, 0x99))
text(s, Inches(0.8), Inches(1.3), Inches(10), Inches(0.5), "PROJ1 – DEMAND RESPONSE (DR)", 14, RGBColor(0x34, 0xD3, 0x99), True)
text(s, Inches(0.8), Inches(2.4), Inches(11.5), Inches(1.6), "GridFlex DR: a no-wire Demand Response management platform", 40, WHITE, True)
text(s, Inches(0.8), Inches(4.0), Inches(11), Inches(0.8),
     "Analyze → Segment → Target → Recommend → Engage → Measure → Improve", 20, RGBColor(0xCB, 0xD5, 0xE1))
text(s, Inches(0.8), Inches(5.3), Inches(11), Inches(0.5), "Team: " + " · ".join(TEAM), 16, WHITE)
text(s, Inches(0.8), Inches(5.8), Inches(11), Inches(0.5),
     "Main reference: IEA (2016) Re-powering Markets, ch. 6 · Complement: Accenture (2015) The New Energy Consumer · 4 December 2026",
     12, RGBColor(0x94, 0xA3, 0xB8))
s.notes_slide.notes_text_frame.text = ("Introduce the team and the goal: a working prototype that shows how a utility can use the "
                                       "smart-meter data it already has to run behavioural (no-wire) demand response.")

# 2 ── Context ────────────────────────────────────────────────────────────────
s = new_slide("Why are we talking about demand response?", "Context and motivation",
              "IEA highlights p.153. Emphasise the four challenges: they structure our platform.")
bullets(s, Inches(0.6), Inches(1.6), Inches(6.4), Inches(4.5), [
    "Decarbonisation brings more variable wind and solar: flexibility must also come from demand",
    "DR can decrease demand when the system is tight and move consumption to hours of abundant low-carbon supply (IEA p.153)",
    "Smart meters and dynamic pricing now make small consumers price-responsive (IEA p.153)",
    "Utilities want to lower costly peaks without building peak capacity",
], 17)
card(s, Inches(7.4), Inches(1.6), Inches(5.3), Inches(4.4), "Four principal challenges (IEA p.153)",
     ["1. Building consumer engagement", "2. Lack of supportive regulatory frameworks", "3. Privacy and cyber security",
      "4. Many fragmented stakeholders", ("→ Our platform addresses each of them: digital engagement, tariff business models, "
                                          "privacy-by-design, one integrated workflow.", {"color": GREEN, "size": 13})], ORANGE, 15)
source(s, "Source: IEA (2016), Re-powering Markets, ch. 6, p.153.")

# 3 ── What is DR ─────────────────────────────────────────────────────────────
s = new_slide("What is Demand Response?", "Definition",
              "Definition p.153; roles p.155. Show the peak window detected on our synthetic portfolio.")
text(s, Inches(0.6), Inches(1.5), Inches(12), Inches(0.9),
     "“Demand response programmes offer the opportunity for electricity consumers to intentionally shift or reduce their load "
     "either in response to price signals or in exchange for an incentive.” (IEA p.153)", 17, NAVY)
for i, (t, b, c) in enumerate([("Peak shaving", "Reduce consumption during tight system conditions → less peak capacity", ORANGE),
                               ("Valley filling", "Increase or shift consumption to hours of ample wind/solar", GREEN),
                               ("Ramp reduction", "Smooth steep ramps by shifting load", BLUE)]):
    card(s, Inches(0.6), Inches(2.6 + i * 1.35), Inches(4.4), Inches(1.2), t, b, c, 13)
picture(s, FIG / "fig_system_profile.png", Inches(5.3), Inches(2.5), w=Inches(7.5))
source(s, "Roles: IEA (2016) p.155, Fig. 6.2. Chart: our synthetic portfolio (100 customers, July), weekday average.")

# 4 ── Why it matters ─────────────────────────────────────────────────────────
s = new_slide("Why Demand Response matters", "Benefits reported by the IEA (historical figures, 2016)",
              "All numbers on this slide are from IEA 2016 and are historical, not current statistics.")
kpi(s, Inches(0.6), Inches(1.7), Inches(2.9), "≈ 15 %", "typical DR potential as share of peak demand (p.154)", GREEN)
kpi(s, Inches(3.7), Inches(1.7), Inches(2.9), "> 150 GW", "modelled EU DR potential by 2050 (p.154)")
kpi(s, Inches(6.8), Inches(1.7), Inches(2.9), "≈ 1/3", "lower UK network reinforcement cost with optimal DR + EVs + heat pumps (p.156)")
kpi(s, Inches(9.9), Inches(1.7), Inches(2.9), "6 %", "of PJM system peak, > 1 million end-use consumers (p.161)")
bullets(s, Inches(0.6), Inches(3.3), Inches(12), Inches(3), [
    "System: helps integrate variable renewables and can address adequacy (pp.154–155)",
    "Networks: alternative to reinforcement, balancing for TSOs, active role of DSOs (pp.155–156)",
    "Environment: CO₂ can fall when demand moves away from fossil-based hours (p.157)",
    "But: DR ≠ energy efficiency — DR is about when we consume (p.156) → we never count shifted energy as a saving",
], 16)
source(s, "Source: IEA (2016), Re-powering Markets, ch. 6, pp.154–161.")

# 5 ── No-wire ────────────────────────────────────────────────────────────────
s = new_slide("No-wire alternatives: change behaviour, not hardware", "Topic 1",
              "Explain the tension: IEA says large-scale DR needs automation (p.157). We test the low-cost first step.")
bullets(s, Inches(0.6), Inches(1.6), Inches(5.6), Inches(4.6), [
    "Only existing hourly meter data + appliances declared by the customer",
    "Actions use features appliances already have: car/charger timer, delay-start, thermostat",
    "Each action is classified: load shifting · energy reduction · peak staggering",
    "Complementary to automation, which the IEA sees as necessary at large scale (p.157)",
], 16)
rows = [("EV charging", "start after 23:00 with the car's timer"), ("Washing machine / dishwasher", "delay-start after 22:00"),
        ("Air conditioning", "pre-cool before 17:00, +2 °C in the peak"), ("Water heater", "heat between 23:00 and 06:00"),
        ("Shops & offices", "after-hours shutdown, back-of-house loads earlier"), ("Industry", "batch processes in the night shift"),
        ("Any customer", "stagger high-power appliances; cut standby")]
rect(s, Inches(6.6), Inches(1.6), Inches(6.1), Inches(0.45), NAVY)
text(s, Inches(6.7), Inches(1.65), Inches(6), Inches(0.4), "11 rules in our recommendation engine (examples)", 14, WHITE, True)
for i, (a, b) in enumerate(rows):
    y = Inches(2.1 + i * 0.6)
    rect(s, Inches(6.6), y, Inches(6.1), Inches(0.55), LIGHT if i % 2 else WHITE)
    text(s, Inches(6.7), y + Inches(0.1), Inches(2.4), Inches(0.4), a, 13, NAVY, True)
    text(s, Inches(9.1), y + Inches(0.1), Inches(3.6), Inches(0.4), b, 13)

# 6 ── DR platforms ───────────────────────────────────────────────────────────
s = new_slide("Demand Response platforms", "Topic 2",
              "Accenture pp.39–41: platform types and characteristics. Our platform combines three types.")
card(s, Inches(0.6), Inches(1.6), Inches(3.9), Inches(2.4), "Data & information services",
     "Usage insights and tariff comparison based on the customer's own history (e.g. mytruecost, Accenture p.40)", BLUE)
card(s, Inches(4.7), Inches(1.6), Inches(3.9), Inches(2.4), "Home management / DR",
     "Personalised recommendations and campaigns (Accenture p.40)", GREEN)
card(s, Inches(8.8), Inches(1.6), Inches(3.9), Inches(2.4), "Energy aggregator",
     "Portfolio view of many small sites, like Flexitricity's 'virtual power station' (Accenture p.40)", ORANGE)
text(s, Inches(0.6), Inches(4.3), Inches(12), Inches(0.5), "Platform characteristics (Accenture p.41) and how we implement them", 16, NAVY, True)
bullets(s, Inches(0.6), Inches(4.8), Inches(12), Inches(2), [
    "Secure: API key on writes, validation, data minimisation · Standardised: CSV hourly readings, OpenAPI REST",
    "Open / networked: API-first design (31 documented endpoints) · Choice: five tariff options compared side by side",
    "Real-time DR services through a platform that leverages smart-meter data (Accenture p.39)",
], 15)

# 7 ── Smart-meter data ───────────────────────────────────────────────────────
s = new_slide("Smart-meter data and consumption history", "Module A",
              "Hourly data is a 'tremendous change' (IEA p.157). Our data is synthetic but realistic; show cleaning.")
picture(s, shot("analytics"), Inches(0.6), Inches(1.6), w=Inches(7.3), border=True)
bullets(s, Inches(8.2), Inches(1.6), Inches(4.6), Inches(5), [
    "100 synthetic customers × 30 days × 24 h = 72 000 readings (kWh)",
    "72 residential · 18 commercial · 10 industrial, 11 hidden archetypes, heat wave",
    f"Defects injected and cleaned: 144 missing, 6 negative, 4 spikes → {summary['dataset']['imputed_cells']} imputed cells (0.21 %)",
    "System peak 931 kW; peak window detected from data: 17:00–21:00",
    "IEA: smart meters collect data hourly; analytics software is needed (p.157)",
], 15)

# 8 ── Segmentation ───────────────────────────────────────────────────────────
s = new_slide("Consumer segmentation with K-Means", "Module B",
              "Labels are not hand-assigned: scoring rules on centroids + Hungarian assignment. ARI on hidden ground truth.")
picture(s, FIG / "fig_segments.png", Inches(0.5), Inches(1.5), w=Inches(7.9))
picture(s, FIG / "fig_silhouette.png", Inches(8.6), Inches(1.5), w=Inches(4.2))
bullets(s, Inches(8.6), Inches(4.1), Inches(4.3), Inches(2.6), [
    "9 standardised load-shape features",
    "k = 2…8 evaluated (silhouette, Davies–Bouldin, Calinski–Harabasz)",
    f"k = {summary['segmentation']['k']}, silhouette {summary['segmentation']['silhouette']:.3f}",
    f"ARI vs hidden archetypes {summary['segmentation']['ari_vs_archetypes']:.2f}",
], 14)
text(s, Inches(0.6), Inches(5.0), Inches(7.8), Inches(1.4),
     "'Flexible residential consumers' (EV owners) have the highest share of shiftable peak load (51 %) — "
     "the natural first target of a no-wire campaign.", 15, GREEN, True)

# 9 ── Targeted communication ─────────────────────────────────────────────────
s = new_slide("Targeted digital communication", "Topic 2 – engagement",
              "Accenture survey 2015 figures. Notifications only to targeted customers — avoids 'too many notifications'.")
picture(s, shot("display"), Inches(0.6), Inches(1.5), h=Inches(3.15), border=True)
picture(s, shot("chat"), Inches(0.6), Inches(4.8), w=Inches(5.9), border=True)
bullets(s, Inches(6.8), Inches(1.6), Inches(6), Inches(5), [
    "Three simulated channels: in-home display, web portal, rule-based chat (no external AI)",
    "One personalised message per targeted customer and campaign — never a broadcast",
    ("Accenture 2015 survey: digitally engaged consumers are more willing to join an energy management programme "
     "(80 % vs 59 %) and trust their provider more (41 % vs 31 %) (pp.15–16)", {}),
    "Too many notifications is a reason to abandon apps (Accenture p.25) → targeting matters",
    "Opt-in respected, as recommended for data sharing (IEA p.158)",
], 15)

# 10 ── Business models ───────────────────────────────────────────────────────
s = new_slide("Business models and dynamic pricing", "Topic 3 – Module F",
              "Prices are illustrative. CPP ~10x normal price follows the DTE order of magnitude (IEA p.168).")
tbl = [("Flat", "one price", "no signal (p.167)"), ("ToU", "peak/shoulder/off-peak", "simple, but fixed periods (pp.167–168)"),
       ("CPP", "very high price on few notified events", "strong targeted signal (p.168)"),
       ("PTR", "rebate per kWh below baseline", "no bill risk, baseline risk (p.169)"),
       ("RTP", "hourly wholesale pass-through", "purest signal, complex (p.168)")]
for i, (a, b, c) in enumerate(tbl):
    y = Inches(1.6 + i * 0.62)
    rect(s, Inches(0.6), y, Inches(5.9), Inches(0.56), LIGHT if i % 2 else WHITE, RGBColor(0xE2, 0xE8, 0xF0))
    text(s, Inches(0.7), y + Inches(0.1), Inches(0.8), Inches(0.4), a, 14, NAVY, True)
    text(s, Inches(1.5), y + Inches(0.03), Inches(2.4), Inches(0.5), b, 11)
    text(s, Inches(3.9), y + Inches(0.03), Inches(2.6), Inches(0.5), c, 11, GREY)
picture(s, FIG / "fig_tariff_bills.png", Inches(6.8), Inches(1.5), w=Inches(6))
bullets(s, Inches(0.6), Inches(4.85), Inches(12.2), Inches(1.8), [
    "Fewer than 20 % of customers on dynamic pricing could reap most of the benefits (Borenstein 2011, IEA p.169)",
    "Wholesale energy is typically < 50 % of the bill, diluting price signals (IEA p.170)",
    "Our simulator separates consumer savings, utility procurement cost and system peak",
], 14)

# 11 ── Real-world feedback ───────────────────────────────────────────────────
s = new_slide("Real-world implementations and lessons", "Topic 4 – historical examples reported by IEA (2016)",
              "Stress these are 2016 historical facts, not today's market state.")
card(s, Inches(0.6), Inches(1.6), Inches(4), Inches(2.4), "PJM (USA)",
     "Capacity market (RPM, 2007). DR ≈ 6 % of peak; 8 GW activated in 2012/13 ≈ 5 % of peak; emergency events ≤ 10/yr, ≤ 6 h; aggregators (CSPs) (pp.161–162)", BLUE, 12)
card(s, Inches(4.75), Inches(1.6), Inches(4), Inches(2.4), "France / EDF",
     "ToU since the 1960s; EJP (a CPP) reached 6 GW in 2000, then fell to 3 GW after liberalisation; NEBEF 2012; capacity mechanism 2015 (p.160)", GREEN, 12)
card(s, Inches(8.9), Inches(1.6), Inches(3.85), Inches(2.4), "Belgium 2014/15",
     "≈ 1.2 GW gap; strategic reserve ≥ 50 MW DR; 850 MW contracted incl. 100 MW DR, mostly one aggregator with ~50 companies (p.163)", ORANGE, 12)
bullets(s, Inches(0.6), Inches(4.3), Inches(12.2), Inches(2.4), [
    "Lessons: capacity markets + aggregators gave predictable revenues; energy-market revenues alone were insufficient (pp.160–161)",
    "Small consumers need aggregation; ancillary services (≤ 10–30 min) require fast, automated response (pp.164–165)",
    "Baselines are central and can be gamed (Baltimore stadium, p.165); double-payment risk (p.166)",
    "Dynamic pricing stays limited by low price volatility and network-tariff design (pp.169–170)",
], 14)

# 12 ── Architecture ──────────────────────────────────────────────────────────
s = new_slide("Proposed solution architecture", "Solution",
              "Layered architecture; services are pure Python and reused by the CLI pipeline.")
picture(s, FIG / "diagram_architecture.png", Inches(0.9), Inches(1.45), h=Inches(5.5))

# 13 ── Technologies & methodology ────────────────────────────────────────────
s = new_slide("Technologies and methodology", "Solution",
              "Mention determinism (seed 42), tests, Docker; method from data to measurement.")
picture(s, FIG / "diagram_pipeline.png", Inches(1.9), Inches(1.4), w=Inches(9.5))
for i, (t, b) in enumerate([("Backend", "Python · FastAPI · Pydantic · Pandas · NumPy · scikit-learn · SQLAlchemy · SQLite/PostgreSQL"),
                            ("Frontend", "React 19 · TypeScript · Vite · Tailwind · Recharts · Lucide"),
                            ("Quality", "75 pytest + 8 Vitest tests · Docker image · seeded & reproducible")]):
    card(s, Inches(0.6 + i * 4.1), Inches(5.45), Inches(3.95), Inches(1.25), t, b, [BLUE, GREEN, ORANGE][i], 11)

# 14 ── Demo workflow ─────────────────────────────────────────────────────────
s = new_slide("Demonstration workflow", "Live demo",
              "Follow docs/LIVE_DEMO_SCRIPT.md. If the system fails, the fallback is announced as pre-generated.")
picture(s, FIG / "diagram_workflow.png", Inches(0.6), Inches(1.4), w=Inches(7.4))
picture(s, shot("campaign"), Inches(8.3), Inches(1.4), h=Inches(2.85), border=True)
picture(s, shot("reco"), Inches(8.3), Inches(4.4), w=Inches(4.5), border=True)
bullets(s, Inches(0.6), Inches(5.0), Inches(7.4), Inches(1.8), [
    "Overview → peak 17–21 h → customer history → clustering → C002 (EV owner)",
    "No-wire recommendation → PTR campaign → simulation → impact → portal → tariffs",
], 14)

# 15 ── Results ───────────────────────────────────────────────────────────────
s = new_slide("Results and impact evaluation (simulated)", "Module G",
              "These are simulation results on synthetic data. Stress shifted vs avoided and the M&V finding.")
kpi(s, Inches(0.6), Inches(1.5), Inches(2.35), f"−{camp['peak_reduction_pct']:.2f} %", f"portfolio peak ({camp['peak_before_kw']:.0f} → {camp['peak_after_kw']:.0f} kW)", GREEN)
kpi(s, Inches(3.1), Inches(1.5), Inches(2.35), f"{camp['participation_rate'] * 100:.0f} %", f"participation ({camp['participants']}/{camp['targeted']})")
kpi(s, Inches(5.6), Inches(1.5), Inches(2.35), f"{camp['energy_shifted_kwh']:.0f} kWh", "shifted — not a saving", BLUE)
kpi(s, Inches(8.1), Inches(1.5), Inches(2.35), f"{camp['energy_avoided_kwh']:.0f} kWh", "genuinely avoided", GREEN)
kpi(s, Inches(10.6), Inches(1.5), Inches(2.2), f"{camp['customer_savings_total']:.0f} €", "customer savings incl. rebates")
picture(s, FIG / "fig_campaign_profile.png", Inches(0.6), Inches(3.0), w=Inches(6.1))
picture(s, FIG / "fig_mv_baseline.png", Inches(6.9), Inches(3.0), w=Inches(6.0))
text(s, Inches(0.6), Inches(5.9), Inches(12.2), Inches(0.8),
     f"M&V: on hot event days the comparable-days baseline measured {camp['measured_reduction_unadjusted_kwh']:.0f} kWh of a true "
     f"{camp['true_reduction_participants_kwh']:.0f} kWh reduction; a capped same-day adjustment measured "
     f"{camp['measured_reduction_adjusted_kwh']:.0f} kWh — the accuracy vs simplicity trade-off of IEA p.165.", 14, NAVY, True)
source(s, "PTR campaign 0.75 €/kWh, 17–21 h, 21/28/29 July 2026, 40 targets; synthetic data, seeded simulation.")

# 16 ── Limitations & recommendations ─────────────────────────────────────────
s = new_slide("Limitations and recommendations", "Critical assessment",
              "Be explicit about what the prototype cannot prove.")
card(s, Inches(0.6), Inches(1.6), Inches(6), Inches(4.9), "Limitations of our solution", [
    "• Synthetic data: shows the method, not real savings",
    "• Participation and flexibility parameters are assumptions (no source provides them)",
    "• Appliance use inferred from hourly data and declarations",
    "• Simulated channels; no customer authentication",
    "• Fast ancillary services out of scope (need automation)",
    "• Labels are heuristic; results depend on the dataset"], ORANGE, 14)
card(s, Inches(6.8), Inches(1.6), Inches(5.95), Inches(4.9), "Recommendations", [
    "• Pilot on real anonymised meter data; calibrate response with randomised trials",
    "• Start with dynamic pricing for the most flexible segments (IEA p.169: < 20 % can bring most benefits)",
    "• Use adjusted baselines and anti-gaming rules for PTR settlement (p.165)",
    "• Build trust: opt-in, transparency, clear pricing (IEA p.158; Accenture p.17)",
    "• Add automation and aggregator market access as a second tier (p.157, p.164)"], GREEN, 14)

# 17 ── Conclusion ────────────────────────────────────────────────────────────
s = new_slide("Conclusion", None, "Close with the loop and the honesty principles.")
bullets(s, Inches(0.6), Inches(1.7), Inches(12), Inches(4.5), [
    "A complete, working DR platform: from hourly meter data to measured impact, with 9 functional sections",
    "No-wire DR is a credible low-cost first step: targeted behavioural actions reduced the simulated peak by ≈ 4 % with 40 customers",
    "Shifted and avoided energy are always separated; baselines are shown with their errors",
    "Business models matter: under a flat tariff, shifting brings no saving to the customer",
    "As the IEA concludes, the consumer is the decisive actor — trust and protection come first (p.171)",
], 19)

# 18 ── References ────────────────────────────────────────────────────────────
s = new_slide("References", None, "Page numbers refer to the printed page numbers of the documents.")
text(s, Inches(0.6), Inches(1.6), Inches(12.2), Inches(5), [
    "International Energy Agency (2016). Re-powering Markets: Market design and regulation during the transition to low-carbon power "
    "systems. OECD/IEA, Paris. Chapter 6 \"Demand response\", pp.153–172 (cited: pp.153–171).",
    "Accenture (2015). The New Energy Consumer: Unleashing Business Value in a Digital World. New Energy Consumer research program "
    "(cited: pp.15–17, 19–20, 25, 39–41, 47).",
    "Works cited inside IEA ch. 6 and referred to on the slides: Borenstein (2011) via IEA p.169; Strbac (2008) via IEA p.156; "
    "RTE (2014) baseline methods via IEA p.166; Hogan (2010) via IEA p.158.",
    "Project repository: source code, tests, documentation and development log (URL to be added by the team).",
    ("All customer data in this project is synthetic; all prices and behavioural parameters are illustrative assumptions; campaign "
     "results are simulations. Generative AI assistance (Claude Code) is documented in Deliverable 7.", {"color": GREY, "size": 13}),
], 15)

OUT.parent.mkdir(exist_ok=True)
prs.save(OUT)
print("ok", OUT, len(prs.slides), "slides")
