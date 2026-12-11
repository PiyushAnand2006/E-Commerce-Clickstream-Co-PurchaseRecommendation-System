"""Generate Word report and PowerPoint deck in `reports/` from real pipeline outputs."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PptRGB
from pptx.util import Inches as PptInches, Pt as PptPt

from src.data_loader import BASE_DIR, OUTPUTS_DIR, PROCESSED_DIR

REPORTS_DIR = BASE_DIR / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"


def generate_report_charts() -> dict[str, Path]:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", palette="Blues_d")

    clicks = pd.read_csv(PROCESSED_DIR / "clean_clicks.csv", parse_dates=["timestamp"])
    buys = pd.read_csv(PROCESSED_DIR / "clean_buys.csv", parse_dates=["timestamp"])
    eval_df = pd.read_csv(OUTPUTS_DIR / "evaluation_metrics.csv")
    rules_df = pd.read_csv(OUTPUTS_DIR / "association_rules.csv")
    charts: dict[str, Path] = {}

    sess_clicks = clicks.groupby("session_id")["item_id"].count()
    sess_unique = clicks.groupby("session_id")["item_id"].nunique()
    total_s = int(pd.concat([clicks["session_id"], buys["session_id"]]).nunique())
    stages = ["All Visits", "Product Views", "Multi-Click (2+)", "Viewed 3+ Products", "Purchases"]
    vals = [total_s, int((sess_clicks >= 1).sum()), int((sess_clicks >= 2).sum()), int((sess_unique >= 3).sum()), int(buys["session_id"].nunique())]

    fig, ax = plt.subplots(figsize=(7.5, 4.0))
    bars = ax.bar(stages, vals, color=["#1D4ED8", "#2563EB", "#3B82F6", "#6366F1", "#10B981"], width=0.55)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + total_s * 0.015, f"{v:,}", ha="center", fontsize=9, fontweight="bold")
    ax.set(title="Session Activity Counts (Yoochoose Sample)", ylabel="Sessions", ylim=(0, max(vals) * 1.15))
    plt.xticks(rotation=12, fontsize=9)
    plt.tight_layout()
    charts["funnel"] = CHARTS_DIR / "shopping_funnel.png"
    fig.savefig(charts["funnel"], dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.8, 3.8))
    melted = eval_df.melt(id_vars=["model"], value_vars=["precision_at_k", "recall_at_k", "hit_rate_at_k"], var_name="Metric", value_name="Score")
    melted["Metric"] = melted["Metric"].map({"precision_at_k": "Precision@5", "recall_at_k": "Recall@5", "hit_rate_at_k": "Hit Rate@5"})
    melted["Score (%)"] = melted["Score"] * 100
    sns.barplot(data=melted, x="Metric", y="Score (%)", hue="model", ax=ax, palette=["#2563EB", "#94A3B8"])
    ax.set(title="Recommendation Evaluation: Apriori vs. Popularity Baseline", xlabel="")
    ax.legend(title="")
    plt.tight_layout()
    charts["evaluation"] = CHARTS_DIR / "model_evaluation.png"
    fig.savefig(charts["evaluation"], dpi=160)
    plt.close(fig)

    if not rules_df.empty:
        fig, ax = plt.subplots(figsize=(6.8, 3.8))
        top_r = rules_df.head(300)
        sc = ax.scatter(top_r["support"], top_r["confidence"] * 100, c=top_r["lift"], cmap="viridis", alpha=0.75, s=36)
        plt.colorbar(sc, ax=ax, label="Lift")
        ax.set(title="Association Rules: Support vs. Confidence (Colored by Lift)", xlabel="Support", ylabel="Confidence (%)")
        plt.tight_layout()
        charts["rules"] = CHARTS_DIR / "rules_scatter.png"
        fig.savefig(charts["rules"], dpi=160)
        plt.close(fig)

    return charts


def _add_doc_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.style = "Light List Accent 1"
    for cell, text in zip(tbl.rows[0].cells, headers):
        cell.text = text
    for row in rows:
        for cell, text in zip(tbl.add_row().cells, row):
            cell.text = text


def build_docx_report(summary: dict, charts: dict[str, Path]) -> Path:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(11)
    title = doc.add_heading("E-Commerce Clickstream & Co-Purchase Recommendation System", level=0)
    title.runs[0].font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
    doc.add_paragraph("Data Mining and Data Warehousing for Third-Year Data Science")

    audit = summary.get("preprocessing_audit", {})
    wh = summary.get("warehouse_counts", {})
    eval_rows = summary.get("evaluation", [])

    doc.add_heading("1. Introduction & Problem Statement", level=1)
    doc.add_paragraph(
        "This system integrates ETL preprocessing, a Star Schema data warehouse, OLAP analytical queries, "
        "Apriori association rule mining, and an interactive Streamlit dashboard to uncover browsing behavior "
        "and deliver co-purchase product recommendations."
    )

    doc.add_heading("2. Dataset & Preprocessing Summary (Modules 1 & 2)", level=1)
    audit_fields = [
        ("Raw Clickstream Rows", "raw_click_rows"), ("Clean Clickstream Rows", "clean_click_rows"),
        ("Click Duplicates Removed", "click_duplicates_removed"), ("Raw Purchase Rows", "raw_buy_rows"),
        ("Clean Purchase Rows", "clean_buy_rows"), ("Invalid Purchase Records Removed", "buy_invalid_values_removed"),
        ("Unique Sessions", "unique_sessions"), ("Unique Products", "unique_products"),
        ("Multi-Item Transaction Baskets", "multi_item_baskets"),
    ]
    _add_doc_table(doc, ["Metric", "Observed Value"], [[lbl, f"{audit.get(k, 0):,}"] for lbl, k in audit_fields])
    doc.add_paragraph(
        "The sample prioritizes multi-item purchase sessions so there are enough baskets for mining. "
        "Session conversion and sales totals describe the sample and cannot be generalized to the retailer. "
        "Yoochoose provides anonymized item and session IDs, clicks and purchases. "
        "Customer identities, product descriptions and cart events are unavailable."
    )

    doc.add_page_break()
    doc.add_heading("3. Star schema and OLAP", level=1)
    doc.add_paragraph(
        "Sampled source rows are staged separately. The clickstream fact stores one cleaned click per row. "
        "The transaction fact stores one purchase line with price, quantity and amount. Both join to session, "
        "product and date dimensions, and clicks also reference the event dimension."
    )
    _add_doc_table(doc, ["Warehouse table", "Rows"], [[name, f"{count:,}"] for name, count in wh.items()])
    doc.add_paragraph(
        "Roll-up groups sales into months and years. Drill-down shows daily revenue. "
        "Slice selects views or purchases. Dice restricts purchases by product, category and month."
    )
    if "olap" in charts:
        doc.add_picture(str(charts["olap"]), width=Inches(5.5))
        doc.add_paragraph("Figure 1. Warehouse schema and interactive OLAP controls.", style="Caption")

    doc.add_page_break()
    doc.add_heading("4. Apriori and recommendation evaluation", level=1)
    doc.add_paragraph(
        "Apriori mines a Boolean session-by-item matrix. Support measures how often an itemset appears. "
        "Confidence estimates how often the consequent appears with the antecedent. "
        "Lift compares that confidence with the consequent's overall frequency."
    )
    doc.add_paragraph(
        f"Frequent itemsets: {summary.get('frequent_itemsets_count', 0):,} | "
        f"Association rules: {summary.get('association_rules_count', 0):,}."
    )
    rules_df = pd.read_csv(OUTPUTS_DIR / "association_rules.csv")
    if not rules_df.empty and {"antecedent_names", "consequent_names"}.issubset(rules_df.columns):
        top_rules = [
            [
                str(r.antecedent_names),
                str(r.consequent_names),
                f"{r.support:.4f}",
                f"{r.confidence * 100:.1f}%",
                f"{r.lift:.2f}x",
            ]
            for r in rules_df.head(3).itertuples()
        ]
        _add_doc_table(doc, ["Antecedent (Buys)", "Consequent (Also Buys)", "Support", "Confidence", "Lift"], top_rules)
    doc.add_paragraph(
        "The seeded 80/20 split holds back entire multi-item baskets. "
        "The product vocabulary, Apriori rules and popularity baseline use only training data. "
        "Each test basket contributes one known item and its remaining items are targets."
    )
    if eval_rows:
        _add_doc_table(
            doc,
            ["Model", "Precision@5", "Recall@5", "Hit Rate@5", "Evaluated Baskets"],
            [[str(r["model"]), f"{r['precision_at_k']:.4f}", f"{r['recall_at_k']:.4f}", f"{r['hit_rate_at_k']:.4f}", f"{r['evaluated_baskets']:,}"] for r in eval_rows],
        )
    if "evaluation" in charts:
        doc.add_picture(str(charts["evaluation"]), width=Inches(5.3))
        doc.add_paragraph("Figure 2. Held-out basket evaluation. Scores reflect the sampled sessions.", style="Caption")

    doc.add_page_break()
    doc.add_heading("5. Dashboard demonstration", level=1)
    doc.add_paragraph(
        "Use Overview to inspect the activity mix, then select a product under Recommendations. "
        "Rules rank results by confidence and lift with a support filter. "
        "The app labels popularity suggestions when it cannot fill the list from rules."
    )
    for key, caption in (("overview", "Figure 3. Overview of sampled browsing and purchasing activity."), ("recommendations", "Figure 4. Ranked co-purchase suggestions.")):
        if key in charts:
            doc.add_picture(str(charts[key]), width=Inches(5.2))
            doc.add_paragraph(caption, style="Caption")
    doc.add_paragraph("Data source: YOOCHOOSE GmbH, ACM RecSys Challenge 2015. https://recsys.acm.org/recsys15/challenge/")

    out_path = REPORTS_DIR / "project_report.docx"
    doc.save(out_path)
    return out_path


def _add_slide(prs: Presentation, title: str, subtitle: str, bullets: list[str] | None = None, image: Path | None = None) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = PptRGB(0xF4, 0xF8, 0xFF)

    tf = slide.shapes.add_textbox(PptInches(0.7), PptInches(0.45), PptInches(11.8), PptInches(1.1)).text_frame
    p = tf.paragraphs[0]
    p.text, p.font.size, p.font.bold, p.font.color.rgb = title, PptPt(28), True, PptRGB(0x1E, 0x3A, 0x8A)
    p2 = tf.add_paragraph()
    p2.text, p2.font.size, p2.font.color.rgb = subtitle, PptPt(14), PptRGB(0x47, 0x55, 0x69)

    if image and bullets:
        slide.shapes.add_picture(str(image), PptInches(0.7), PptInches(1.8), width=PptInches(7.3))
        btf = slide.shapes.add_textbox(PptInches(8.3), PptInches(1.9), PptInches(4.5), PptInches(4.5)).text_frame
    elif image:
        slide.shapes.add_picture(str(image), PptInches(1.5), PptInches(1.7), width=PptInches(10.0))
        return
    else:
        btf = slide.shapes.add_textbox(PptInches(0.7), PptInches(1.9), PptInches(11.5), PptInches(4.8)).text_frame

    for line in bullets or []:
        bp = btf.add_paragraph()
        bp.text, bp.font.size, bp.font.color.rgb, bp.space_after = line, PptPt(16), PptRGB(0x0F, 0x17, 0x2A), PptPt(12)


def build_pptx_deck(summary: dict, charts: dict[str, Path]) -> Path:
    prs = Presentation()
    prs.slide_width, prs.slide_height = PptInches(13.333), PptInches(7.5)
    audit = summary.get("preprocessing_audit", {})
    eval_rows = summary.get("evaluation", [])

    _add_slide(prs, "E-Commerce Clickstream & Co-Purchase Recommendation System", "DMDW Mini-Project | Python, Star Schema, OLAP, Apriori & Streamlit", [
        f"- Dataset: Yoochoose RecSys 2015 ({audit.get('unique_sessions', 0):,} sessions)",
        f"- Clean Events: {audit.get('clean_click_rows', 0):,} clicks | {audit.get('clean_buy_rows', 0):,} purchases",
        f"- Data Warehouse: Star Schema (4 dimensions + 2 fact tables)",
        f"- Mined Output: {summary.get('frequent_itemsets_count', 0):,} itemsets | {summary.get('association_rules_count', 0):,} rules",
    ])
    _add_slide(prs, "System Architecture & Star Schema", "End-to-end ETL from raw Yoochoose logs to OLAP & BI", [
        "1. Collection: Chunked ingestion of yoochoose-clicks.dat & yoochoose-buys.dat",
        "2. Preprocessing: Deduplication, datetime normalization, basket generation",
        "3. Data Warehouse: dim_session, dim_product, dim_time, dim_event + 2 fact tables",
        "4. OLAP: Roll-up, Drill-down, Slice, and Dice SQL queries",
        "5. Recommendations: Apriori ranked by Confidence & Lift + popularity fallback",
    ])
    _add_slide(prs, "Browsing and Purchasing Activity", "Session counts for each activity in the selected sample", image=charts.get("funnel"))
    _add_slide(
        prs,
        "Apriori Evaluation vs. Popularity Baseline",
        "Held-out test evaluation using Precision@5 and Recall@5",
        [f"{r['model']}\nP@5: {r['precision_at_k']:.4f} | R@5: {r['recall_at_k']:.4f} | Hit@5: {r['hit_rate_at_k']:.4f}" for r in eval_rows],
        charts.get("evaluation"),
    )
    for key, title, subtitle in (
        ("overview", "Explore the Sample", "See the session, click and purchase measures in the live dashboard"),
        ("recommendations", "Recommend Products", "Choose an item ID and inspect support, confidence and lift"),
        ("olap", "Query the Warehouse", "Filter purchase facts by product and month with OLAP Dice"),
    ):
        if key in charts:
            _add_slide(prs, title, subtitle, image=charts[key])
    _add_slide(prs, "What the Results Show", "Interpretation and limitations", [
        "Compare both models on the same held-out purchase sessions.",
        "Traffic and conversion figures describe the intentionally sampled sessions.",
        "Yoochoose tracks sessions and anonymized items. It supplies no customer identities or cart events.",
        "Source: YOOCHOOSE GmbH, ACM RecSys Challenge 2015.",
    ])

    out_path = REPORTS_DIR / "presentation.pptx"
    prs.save(out_path)
    return out_path


def generate_all_reports() -> None:
    summary_path = OUTPUTS_DIR / "pipeline_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    charts = generate_report_charts()
    for name in ("overview", "recommendations", "olap"):
        screenshot = REPORTS_DIR / "screenshots" / f"{name}.png"
        if screenshot.is_file():
            charts[name] = screenshot
    print("Generated:", build_docx_report(summary, charts))
    print("Generated:", build_pptx_deck(summary, charts))


if __name__ == "__main__":
    generate_all_reports()
