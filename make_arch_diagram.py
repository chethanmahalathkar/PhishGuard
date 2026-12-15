"""
Generates a clean, publication-grade System Architecture diagram for PhishGuard
at 300 DPI for inclusion in Chapter 4 (Design) of the ML Technical Report.
"""

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT_PATH = Path(__file__).resolve().parent / "figures" / "fig0_architecture.png"


def draw_box(ax, x, y, w, h, title, subtitle, facecolor, edgecolor, title_color="#0F172A"):
    box = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.008,rounding_size=0.018",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=1.5,
        zorder=3,
    )
    ax.add_patch(box)
    ax.text(
        x + w / 2,
        y + h * 0.67,
        title,
        ha="center",
        va="center",
        fontsize=9.6,
        fontweight="bold",
        color=title_color,
        family="sans-serif",
        zorder=4,
    )
    ax.text(
        x + w / 2,
        y + h * 0.30,
        subtitle,
        ha="center",
        va="center",
        fontsize=7.8,
        color="#334155",
        family="sans-serif",
        linespacing=1.25,
        zorder=4,
    )


def draw_arrow(ax, x1, y1, x2, y2, label=None, label_offset=(0, 0.025)):
    arr = FancyArrowPatch(
        (x1, y1),
        (x2, y2),
        arrowstyle="-|>,head_length=5.5,head_width=3.2",
        color="#475569",
        linewidth=1.5,
        zorder=5,
        mutation_scale=1.0,
    )
    ax.add_patch(arr)
    if label:
        mx = (x1 + x2) / 2 + label_offset[0]
        my = (y1 + y2) / 2 + label_offset[1]
        ax.text(
            mx,
            my,
            label,
            ha="center",
            va="center",
            fontsize=7.6,
            color="#334155",
            fontstyle="italic",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#CBD5E1", linewidth=0.6, alpha=0.95),
            zorder=6,
        )


def draw_ortho_step(ax, x1, y1, x2, y2, mid_y, label=None, label_x=None):
    """Draw a clean orthogonal stepped connector with no overlapping diagonal crossing."""
    ax.plot([x1, x1, x2], [y1, mid_y, mid_y], color="#475569", linewidth=1.5, zorder=5)
    arr = FancyArrowPatch(
        (x2, mid_y),
        (x2, y2),
        arrowstyle="-|>,head_length=5.5,head_width=3.2",
        color="#475569",
        linewidth=1.5,
        zorder=5,
    )
    ax.add_patch(arr)
    if label:
        lx = label_x if label_x is not None else (x1 + x2) / 2
        ax.text(
            lx,
            mid_y,
            label,
            ha="center",
            va="center",
            fontsize=7.6,
            color="#334155",
            fontstyle="italic",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#CBD5E1", linewidth=0.6, alpha=0.98),
            zorder=6,
        )


def main():
    fig, ax = plt.subplots(figsize=(11.5, 6.8), dpi=300)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    # Title banner
    ax.text(
        0.5,
        0.96,
        "PhishGuard System Architecture: Leakage-Free Feature Extraction, Cost-Sensitive Stacking & Adversarial Guard",
        ha="center",
        va="center",
        fontsize=11.3,
        fontweight="bold",
        color="#0F172A",
    )

    # Layer background bands with clean vertical spacing between bands for stepped arrows
    bands = [
        (0.02, 0.725, 0.96, 0.195, "#F8FAFC", "#CBD5E1", "1. Data Ingestion & Leakage-Free Feature Pipeline"),
        (0.02, 0.385, 0.96, 0.275, "#F0F9FF", "#BAE6FD", "2. Imbalance-Aware Training & Cost-Sensitive Stacking Ensemble"),
        (0.02, 0.045, 0.96, 0.275, "#F0FDF4", "#BBF7D0", "3. Hybrid Adversarial Guard, Explainability & Web Deployment"),
    ]
    for bx, by, bw, bh, fc, ec, lbl in bands:
        rect = FancyBboxPatch(
            (bx, by),
            bw,
            bh,
            boxstyle="round,pad=0.006,rounding_size=0.015",
            facecolor=fc,
            edgecolor=ec,
            linewidth=1.1,
            linestyle="--",
            zorder=1,
        )
        ax.add_patch(rect)
        ax.text(bx + 0.015, by + bh - 0.021, lbl, ha="left", va="center", fontsize=8.5, fontweight="bold", color="#1E293B", zorder=2)

    # Row 1: Input -> Parser -> Feature Families
    draw_box(
        ax, 0.04, 0.745, 0.175, 0.12,
        "Raw URL / Batch CSV",
        "PhiUSIIL (235,795 URLs)\nor Live User Query",
        "#FFFFFF", "#64748B",
    )
    draw_box(
        ax, 0.25, 0.745, 0.205, 0.12,
        "Host & Confounder Filter",
        "Extract Root Host; Exclude\nhttps & path_len Leakage",
        "#FEF3C7", "#D97706",
    )
    draw_box(
        ax, 0.49, 0.745, 0.225, 0.12,
        "Information-Theoretic Block",
        "Shannon H(U), KL-Div D_KL,\nChar-Class & Subdomain Entropy",
        "#E0F2FE", "#0284C7",
    )
    draw_box(
        ax, 0.75, 0.745, 0.21, 0.12,
        "Structural & Adversarial Block",
        "24 Host Features: Brand Sim,\nIDN Homoglyphs, DGA Ratio",
        "#E0F2FE", "#0284C7",
    )

    draw_arrow(ax, 0.223, 0.805, 0.242, 0.805)
    draw_arrow(ax, 0.463, 0.805, 0.482, 0.805)
    draw_arrow(ax, 0.723, 0.805, 0.742, 0.805)

    # Row 2: Feature Matrix -> 3 Regimes / Base Learners -> Meta-Learner
    draw_box(
        ax, 0.04, 0.415, 0.185, 0.185,
        "24-Dim Feature Vector X",
        "Stratified 80/20 Split &\n5-Fold OOF Evaluation",
        "#FFFFFF", "#0284C7",
    )
    draw_box(
        ax, 0.265, 0.518, 0.22, 0.088,
        "Imbalance Ablation Study",
        "Original | SMOTE | Cost-Sensitive",
        "#EDE9FE", "#7C3AED",
    )
    draw_box(
        ax, 0.265, 0.405, 0.22, 0.088,
        "Cost-Sensitive Base Learners",
        "LightGBM + XGBoost + ExtraTrees\n(Weighted Minority Loss)",
        "#DBEAFE", "#2563EB",
    )
    draw_box(
        ax, 0.535, 0.415, 0.195, 0.185,
        "Out-of-Fold Stacking\nMeta-Learner",
        "Logistic Regression\nP_stack(y=1 | OOF Probs)",
        "#FCE7F3", "#DB2777",
    )
    draw_box(
        ax, 0.765, 0.415, 0.195, 0.185,
        "Model Validation",
        "PR-AUC, MCC, Brier Score,\n5-Fold CV & McNemar Test",
        "#FFFFFF", "#0F766E",
    )

    # Orthogonal connector from Row 1 to Row 2 inside clean gap (y=0.692)
    draw_ortho_step(
        ax, 0.855, 0.737, 0.1325, 0.608, mid_y=0.692,
        label="24-Feature Host Matrix X (Leakage-Free)", label_x=0.50,
    )
    draw_arrow(ax, 0.233, 0.545, 0.257, 0.562)
    draw_arrow(ax, 0.233, 0.465, 0.257, 0.449)
    draw_arrow(ax, 0.493, 0.449, 0.527, 0.48, label="3-Col OOF", label_offset=(0, 0.025))
    draw_arrow(ax, 0.738, 0.508, 0.757, 0.508)

    # Row 3: Deterministic Guard -> Scoring & Attribution -> Streamlit App
    draw_box(
        ax, 0.04, 0.075, 0.26, 0.18,
        "Adversarial Stress Guard\napply_adversarial_guard()",
        "Detects Cyrillic/Mixed-Script IDN,\nPunycode xn-- & Brand Typosquats\nEnforces Floor Risk P >= 0.85 / 0.90",
        "#FEE2E2", "#DC2626",
    )
    draw_box(
        ax, 0.35, 0.075, 0.27, 0.18,
        "Local Baseline Attribution &\nDecision Thresholding",
        "Training-Median Feature Replacement\nIdentifies Top Risk Drivers per URL\n(0.50 Decision Threshold)",
        "#DCFCE7", "#16A34A",
    )
    draw_box(
        ax, 0.67, 0.075, 0.29, 0.18,
        "PhishGuard Streamlit Web App\n(4-Tab Live Deployment)",
        "1. Live URL Inspector  2. Stress-Tester\n3. Model Benchmarks    4. Batch CSV",
        "#FFFFFF", "#15803D",
    )

    # Orthogonal connector from Row 2 Meta-Learner to Row 3 Guard inside clean gap (y=0.352)
    draw_ortho_step(
        ax, 0.6325, 0.407, 0.17, 0.263, mid_y=0.352,
        label="Base Ensemble Probability P_stack", label_x=0.40,
    )
    draw_arrow(ax, 0.308, 0.165, 0.342, 0.165, label="P_final", label_offset=(0, 0.028))
    draw_arrow(ax, 0.628, 0.165, 0.662, 0.165)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout(pad=0.3)
    fig.savefig(OUT_PATH, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved architecture diagram to {OUT_PATH}")


if __name__ == "__main__":
    main()
