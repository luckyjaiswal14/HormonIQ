"""Premium PDF health report (ReportLab + Matplotlib)."""
from __future__ import annotations

import io
from datetime import date, datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import BaseDocTemplate, Frame, Image, KeepTogether, PageTemplate, Paragraph, Spacer, Table, TableStyle  # noqa: E402

from .. import health_spec as hs  # noqa: E402

NAVY, BLUE, CYAN = colors.HexColor("#101828"), colors.HexColor("#3978F6"), colors.HexColor("#69D4F2")
TEAL, AMBER, CORAL, BG, GREY = colors.HexColor("#16A394"), colors.HexColor("#E8A33A"), colors.HexColor("#E76F7A"), colors.HexColor("#F5F8FC"), colors.HexColor("#667085")

S = {
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=20, textColor=NAVY, spaceAfter=4, leading=24),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=13, textColor=colors.HexColor("#173B66"), spaceBefore=12, spaceAfter=4, leading=16),
    "body": ParagraphStyle("b", fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#344054"), leading=13, alignment=TA_LEFT),
    "small": ParagraphStyle("s", fontName="Helvetica", fontSize=7.5, textColor=GREY, leading=10),
    "tag": ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=7, textColor=colors.white, leading=9),
}
TAGS = {"patient": ("PATIENT-PROVIDED", BLUE), "lab": ("LABORATORY / IMAGING", TEAL), "model": ("MODEL-DERIVED", colors.HexColor("#7A5AF8")),
        "sim": ("SIMULATED PROJECTION", AMBER), "clin": ("CLINICIAN-ENTERED", colors.HexColor("#173B66"))}


def _section(title: str, tag: str) -> Table:
    label, col = TAGS[tag]
    t = Table([[Paragraph(title, S["h2"]), Paragraph(label, S["tag"])]], colWidths=[130 * mm, 40 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (1, 0), (1, 0), col), ("ALIGN", (1, 0), (1, 0), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("LEFTPADDING", (1, 0), (1, 0), 4), ("RIGHTPADDING", (1, 0), (1, 0), 4), ("TOPPADDING", (1, 0), (1, 0), 3), ("BOTTOMPADDING", (1, 0), (1, 0), 3),
                           ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#D0D5DD"))]))
    return t


def _table(rows: list[list], widths: list[float] | None = None, header: bool = True) -> Table:
    data = [[Paragraph(str(c), S["body"]) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#EAECF0")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), BG), ("LINEBELOW", (0, 0), (-1, 0), 0.8, BLUE)]
    t.setStyle(TableStyle(st))
    return t


def _fig_to_img(fig, width_mm: float) -> Image:
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=170, bbox_inches="tight", transparent=False, facecolor="white"); plt.close(fig); buf.seek(0)
    from PIL import Image as PI
    w, h = PI.open(io.BytesIO(buf.getvalue())).size
    buf.seek(0)
    return Image(buf, width=width_mm * mm, height=width_mm * mm * h / w)


def _shap_chart(contribs: list[dict]) -> Image:
    items = sorted(contribs[:8], key=lambda d: d["contribution"])
    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    ax.barh([i["label"][:34] for i in items], [i["contribution"] for i in items], color=["#E76F7A" if i["contribution"] > 0 else "#16A394" for i in items])
    ax.axvline(0, color="#98A2B3", lw=0.8); ax.set_xlabel("Contribution to demo-scorer logit (red raises, green lowers)", fontsize=7)
    ax.tick_params(labelsize=7); [ax.spines[s].set_visible(False) for s in ("top", "right")]
    return _fig_to_img(fig, 150)


def _twin_chart(scenarios: list[dict]) -> Image | None:
    if not scenarios:
        return None
    keys = [("insulin", "Fasting insulin (µIU/mL)"), ("homa_ir", "HOMA-IR"), ("bmi", "BMI (kg/m²)"), ("testosterone", "Total testosterone (ng/dL)")]
    pal = ["#98A2B3", "#3978F6", "#16A394", "#E8A33A", "#E76F7A"]
    fig, axs = plt.subplots(1, 4, figsize=(9.2, 2.3))
    for ax, (k, lab) in zip(axs, keys):
        for i, sc in enumerate(scenarios):
            s = sc["trajectory"]["series"][k]; m = sc["trajectory"]["months"]
            ax.plot(m, s["mean"], color=pal[i % len(pal)], lw=1.6, label=sc["name"][:22], ls="--" if sc["kind"] == "baseline" else "-")
            if s.get("lo"):
                ax.fill_between(m, s["lo"], s["hi"], color=pal[i % len(pal)], alpha=0.08)
        ax.set_title(lab, fontsize=7.5); ax.tick_params(labelsize=6.5); ax.set_xlabel("months", fontsize=6.5)
        [ax.spines[s_].set_visible(False) for s_ in ("top", "right")]
    axs[0].legend(fontsize=6, frameon=False)
    fig.tight_layout()
    return _fig_to_img(fig, 170)


def _logo(canvas, x, y, size=9 * mm):
    canvas.saveState(); canvas.setFillColor(BLUE); canvas.circle(x + size / 2, y + size / 2, size / 2, fill=1, stroke=0)
    canvas.setFillColor(CYAN); canvas.circle(x + size * 0.68, y + size * 0.62, size * 0.2, fill=1, stroke=0)
    canvas.setFillColor(colors.white); canvas.setFont("Helvetica-Bold", size * 0.62); canvas.drawCentredString(x + size * 0.44, y + size * 0.26, "H"); canvas.restoreState()


def build_pdf(*, patient: dict, snap: dict, comp: dict, assessment: dict | None, shap: dict | None, twin: dict | None, scenarios: list[dict], notes: list[dict],
              scan: dict | None, generated_by: str, synthetic: bool) -> bytes:
    buf = io.BytesIO()
    W, H = A4

    def page(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(NAVY); canvas.rect(0, H - 22 * mm, W, 22 * mm, fill=1, stroke=0)
        _logo(canvas, 15 * mm, H - 17 * mm)
        canvas.setFillColor(colors.white); canvas.setFont("Helvetica-Bold", 13); canvas.drawString(27 * mm, H - 11.5 * mm, "HormonIQ")
        canvas.setFont("Helvetica", 7.5); canvas.setFillColor(CYAN); canvas.drawString(27 * mm, H - 15.5 * mm, "Understand Your Hormonal Health. Simulate Your Future. Make Informed Decisions.")
        if synthetic:
            canvas.setFillColor(AMBER); canvas.roundRect(W - 78 * mm, H - 15 * mm, 63 * mm, 8 * mm, 2, fill=1, stroke=0)
            canvas.setFillColor(NAVY); canvas.setFont("Helvetica-Bold", 7); canvas.drawCentredString(W - 46.5 * mm, H - 12 * mm, "SYNTHETIC DEMONSTRATION DATA")
        canvas.setFillColor(GREY); canvas.setFont("Helvetica", 6.5)
        canvas.drawString(15 * mm, 11 * mm, "Research prototype. AI outputs and simulated projections are NOT medical diagnoses and do not replace a qualified clinician.")
        canvas.drawRightString(W - 15 * mm, 11 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = BaseDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=28 * mm, bottomMargin=18 * mm, title="HormonIQ Health Report", author="HormonIQ")
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")], onPage=page)])
    el: list = []
    el += [Paragraph("Health Intelligence Report", S["h1"]),
           Paragraph(f"Patient identifier: <b>{patient['pseudonym']}</b> &nbsp;·&nbsp; Assessment date: <b>{(assessment or {}).get('created_at', datetime.utcnow().isoformat())[:10]}</b> &nbsp;·&nbsp; Generated {date.today().isoformat()} by {generated_by}", S["body"]),
           Spacer(1, 4)]
    disc = Table([[Paragraph("<b>Important:</b> This report was produced by a research prototype (clinical decision-support research tool). Model outputs and simulated projections are "
                             "<b>not medical diagnoses</b>, are not clinically validated, and must be reviewed by a qualified healthcare professional. No medication changes are recommended.", S["body"])]],
                 colWidths=[180 * mm])
    disc.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3E2")), ("BOX", (0, 0), (-1, -1), 0.5, AMBER), ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    el += [disc]

    # clinical profile
    el += [_section("Clinical profile", "patient")]
    c = snap["clinical"]
    rows = [["Measure", "Value", "Recorded"]] + [[f["label"], f"{c[f['key']]['value']} {f['unit']}", c[f["key"]]["date"]] for f in hs.CLINICAL_FIELDS if f["key"] in c]
    if "cycle_regularity" in c:
        rows.append(["Menstrual cycle", c["cycle_regularity"]["value"], c["cycle_regularity"]["date"]])
    if len(rows) == 1:
        rows.append(["No clinical measurements recorded", "—", "—"])
    el += [_table(rows, [75 * mm, 60 * mm, 45 * mm])]

    # hormonal
    el += [_section("Hormonal and biochemical profile", "lab")]
    rows = [["Analyte", "Value", "Lab reference range (as entered)", "Date"]]
    for k, v in snap["hormonal"].items():
        spec = hs.HORMONAL_ANALYTES.get(k, {"label": k})
        rng = f"{v['ref_low']}–{v['ref_high']}" if v.get("ref_low") is not None and v.get("ref_high") is not None else "not provided"
        flag = ""
        if v.get("ref_low") is not None and v["value"] < v["ref_low"]:
            flag = " (below range)"
        if v.get("ref_high") is not None and v["value"] > v["ref_high"]:
            flag = " (above range)"
        rows.append([spec["label"] + (" (derived)" if v.get("derived") else ""), f"{v['value']} {v['unit']}{flag}", rng, v["date"]])
    if len(rows) == 1:
        rows.append(["No assays recorded", "—", "—", "—"])
    el += [_table(rows, [50 * mm, 50 * mm, 52 * mm, 28 * mm])]

    # lifestyle
    el += [_section("Lifestyle profile", "patient")]
    l = snap["lifestyle"]
    rows = [["Measure", "Value", "Recorded"]] + [[f["label"], f"{l[f['key']]['value']} {f['unit']}", l[f["key"]]["date"]] for f in hs.LIFESTYLE_FIELDS if f["key"] in l]
    if len(rows) == 1:
        rows.append(["No lifestyle data recorded", "—", "—"])
    el += [_table(rows, [75 * mm, 60 * mm, 45 * mm])]

    # psych
    el += [_section("Psychological assessment summary", "patient")]
    rows = [["Screening instrument", "Score", "Range", "Date"]] + [[hs.INSTRUMENTS[k]["label"], v["value"], v["band"], v["date"]] for k, v in snap["psychological"].items()]
    if len(rows) == 1:
        rows.append(["None recorded", "—", "—", "—"])
    el += [_table(rows, [75 * mm, 25 * mm, 45 * mm, 35 * mm]),
           Paragraph("Screening scores describe symptom ranges only and are not diagnoses. Please speak with a healthcare professional about any concerns.", S["small"])]

    # ultrasound
    el += [_section("Ultrasound analysis", "lab")]
    if scan:
        a = scan.get("analysis")
        rows = [["Scan date", scan["scan_date"]], ["Image", f"{scan['width']}×{scan['height']} px, {scan['file_format'].upper()}"],
                ["Manual measurements (clinician-reported)", f"AFC L/R: {scan.get('afc_left')}/{scan.get('afc_right')}; volume L/R (mL): {scan.get('volume_left_ml')}/{scan.get('volume_right_ml')}"]]
        if a:
            rows += [["Technical quality", f"{a['quality']['status']} {('– ' + '; '.join(a['quality']['reasons'])) if a['quality']['reasons'] else ''}"],
                     ["Model inference", a["model_status"].replace("_", " ") + " – " + (a.get("model_output") or {}).get("message", "")]]
        el += [_table(rows, [60 * mm, 120 * mm], header=False)]
    else:
        el += [Paragraph("No ultrasound scan on file.", S["body"])]

    # model risk
    el += [_section("Model-generated risk estimate", "model")]
    if assessment:
        demo = assessment["output_kind"] == "demo_estimate"
        col = CORAL if assessment["risk_class"] == "higher_association" else AMBER if assessment["risk_class"] == "intermediate" else TEAL
        big = Table([[Paragraph(f"<font size=22 color='{col.hexval()}'><b>{assessment['score']:.2f}</b></font>", S["body"]),
                      Paragraph(f"<b>{assessment['risk_class'].replace('_', ' ').title()}</b><br/>Heuristic band {assessment['score_low']:.2f}–{assessment['score_high']:.2f} · input completeness {int(assessment['completeness'] * 100)}%<br/>"
                                f"<font color='#B54708'><b>{'DEMONSTRATION ESTIMATE – fixed-weight demo scorer; not trained, calibrated or clinically validated.' if demo else 'Output of a user-registered trained checkpoint.'}</b></font>", S["body"])]],
                    colWidths=[30 * mm, 150 * mm])
        big.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BG), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#D0D5DD"))]))
        el += [big]
    else:
        el += [Paragraph("No risk assessment has been run for this patient.", S["body"])]

    # XAI
    el += [_section("Explainable AI findings", "model")]
    if assessment and assessment.get("contributions"):
        el += [_shap_chart(assessment["contributions"])]
        if shap and shap.get("status") == "ok":
            el += [Paragraph(f"KernelSHAP (additivity gap {shap['additivity_gap']}): top drivers – " + ", ".join(f"{c['label']} ({c['shap']:+.3f})" for c in shap["contributions"][:4]) + f". {shap['scope_note']}", S["small"])]
    else:
        el += [Paragraph("No feature attributions available.", S["body"])]
    el += [Paragraph("Grad-CAM++ visual explanation: not generated – requires a trained CNN checkpoint, and no heatmap is ever fabricated.", S["small"])]

    # Twin
    el += [_section("Digital Twin projections and scenario comparison", "sim")]
    if twin and scenarios:
        st = twin["state"]
        el += [_table([["Component", "Current state"] ] + [[f"{twin['state_labels'][k]} ({twin['state_units'][k]})", st[k]] for k in st], [90 * mm, 40 * mm])]
        img = _twin_chart(scenarios)
        if img:
            el += [Spacer(1, 4), img]
        hdr = ["Scenario", "Insulin chg %", "HOMA-IR chg %", "BMI chg %", "Testosterone chg %", "Horizon"]
        rows = [hdr] + [[s["name"], s["summary"]["insulin"]["pct"], s["summary"]["homa_ir"]["pct"], s["summary"]["bmi"]["pct"], s["summary"]["testosterone"]["pct"], f"{s['horizon_months']} mo"] for s in scenarios]
        el += [_table(rows, [55 * mm, 25 * mm, 28 * mm, 22 * mm, 30 * mm, 20 * mm]),
               Paragraph("<b>Assumptions:</b> " + " ".join(twin.get("assumptions", [])[:4]), S["small"]),
               Paragraph("RESEARCH-MODEL PROJECTIONS – not guaranteed biological responses, not medical advice.", S["small"])]
    else:
        el += [Paragraph("Digital Twin not initialised or no scenarios saved.", S["body"])]

    # missing + limitations
    el += [_section("Missing information", "patient")]
    miss = [f"{d.title()}: " + ", ".join(m) for d, m in comp["missing"].items() if m]
    el += [Paragraph(f"Overall data completeness {int(comp['overall'] * 100)}%. " + ("; ".join(miss) if miss else "No gaps against the expected field list."), S["body"])]
    el += [_section("Model limitations", "model")]
    lims = (assessment or {}).get("limitations") or ["No assessment run."]
    el += [Paragraph("• " + "<br/>• ".join(lims), S["body"])]

    el += [_section("Clinician notes", "clin")]
    if notes:
        el += [_table([["Date", "Author", "Note"]] + [[n["created_at"][:10], n["author"], n["body"]] for n in notes], [25 * mm, 40 * mm, 115 * mm])]
    else:
        el += [Paragraph("No clinician notes recorded.", S["body"])]
    doc.build(el)
    return buf.getvalue()
