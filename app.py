import json
import os

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from features import FEATURE_NAMES, apply_adversarial_guard, extract_url_features, normalize_homoglyphs

st.set_page_config(
    page_title="PhishGuard — Imbalance-Aware Phishing URL Detector",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle professional styling & prevent metric truncation at laptop viewport widths
st.markdown("""
<style>
    [data-testid="stMetricValue"] {
        font-size: 1.35rem !important;
        white-space: nowrap;
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.82rem !important;
    }
    [data-testid="stMetric"] {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        padding: 10px 12px;
    }
    .verdict-phish {
        background-color: #fef2f2;
        border-left: 5px solid #dc2626;
        padding: 12px 16px;
        border-radius: 6px;
        color: #991b1b;
        font-weight: 600;
    }
    .verdict-legit {
        background-color: #f0fdf4;
        border-left: 5px solid #16a34a;
        padding: 12px 16px;
        border-radius: 6px;
        color: #166534;
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BUNDLE_PATH = os.path.join(BASE_DIR, 'models', 'phishguard_bundle.joblib')
METRICS_PATH = os.path.join(BASE_DIR, 'models', 'metrics_summary.json')
FIGURES_DIR = os.path.join(BASE_DIR, 'figures')
SAMPLE_PATH = os.path.join(BASE_DIR, 'data', 'benchmark_sample.csv')


@st.cache_resource
def load_artifacts():
    bundle = joblib.load(BUNDLE_PATH)
    with open(METRICS_PATH, 'r') as f:
        metrics = json.load(f)
    return bundle, metrics


def explain_local_prediction(model, feat_dict: dict, train_medians: dict, feature_names: list) -> pd.DataFrame:
    """Median-replacement local feature attribution: measure delta-prob when replacing each feature with training median."""
    x_obs = pd.DataFrame([feat_dict], columns=feature_names)
    base_prob = float(model.predict_proba(x_obs)[0, 1])
    rows = []
    for col in feature_names:
        x_cf = x_obs.copy()
        x_cf[col] = train_medians[col]
        cf_prob = float(model.predict_proba(x_cf)[0, 1])
        diff = base_prob - cf_prob
        rows.append({
            'Feature': col,
            'Observed': round(float(feat_dict[col]), 4),
            'Train Median': round(float(train_medians[col]), 4),
            'Risk Contribution (Δp)': diff,
        })
    df_exp = pd.DataFrame(rows)
    df_exp['AbsDiff'] = df_exp['Risk Contribution (Δp)'].abs()
    return df_exp.sort_values('AbsDiff', ascending=False).drop(columns=['AbsDiff']).reset_index(drop=True)


def main():
    if not os.path.exists(BUNDLE_PATH):
        st.error("Trained model artifacts not found. Run `python train_pipeline.py` first.")
        return

    bundle, summary = load_artifacts()
    models = bundle['models']
    thresholds = bundle['thresholds']
    train_medians = bundle['train_medians']
    stack_model = models['PhishGuard Stacking']
    default_thr = thresholds['PhishGuard Stacking']

    # Sidebar
    st.sidebar.title("🛡️ PhishGuard ML")
    st.sidebar.caption("Course: Machine Learning [24AD51] | RIT AI & DS")
    st.sidebar.markdown("---")
    custom_thr = st.sidebar.slider(
        "Decision Threshold (τ)",
        min_value=0.10,
        max_value=0.90,
        value=round(float(default_thr), 3),
        step=0.01,
        help="Cost-sensitive optimal threshold tuned on training F1/PR trade-off."
    )
    ds = summary['dataset']
    st.sidebar.markdown("### Benchmark Summary")
    st.sidebar.write(f"**Dataset:** PhiUSIIL (Scheme-Agnostic)")
    st.sidebar.write(f"**Unique Domains:** {ds['benchmark_total']:,}")
    st.sidebar.write(f"**Imbalance Ratio:** 9 : 1 ({ds['prevalence_pct']}% Phishing)")
    st.sidebar.write(f"**Excluded Leakage:** `is_https` (KS={ds['excluded_https_ks']}), `path_len` (KS={ds.get('excluded_path_ks', 'N/A')})")

    st.title("PhishGuard: Imbalance-Aware Phishing URL & Malicious Domain Detector")
    st.markdown(
        "Zero-fetch, scheme-agnostic phishing URL detection combining **Information-Theoretic Signals** "
        "(Shannon Entropy, KL-Divergence, Vowel-Consonant Entropy), **Squatting/Homoglyph Analysis**, and a "
        "**Cost-Sensitive Stacking Ensemble (RF + XGBoost + LightGBM)**."
    )

    tab1, tab2, tab3, tab4 = st.tabs([
        "🔍 Live URL Inspector",
        "⚔️ Adversarial Stress-Tester",
        "📊 Model Benchmarks & Ablation",
        "📂 Batch URL Scanner",
    ])

    # ------------------------------------------------------------------
    # TAB 1: LIVE URL INSPECTOR
    # ------------------------------------------------------------------
    with tab1:
        presets = {
            "Custom URL": "",
            "Legitimate — Google Search": "https://www.google.com/search?q=machine+learning+rit",
            "Phishing — Typosquatted PayPal": "https://www.paypa1-secure-verify.com/account/login",
            "Phishing — Cyrillic IDN Homoglyph": "https://www.\u0440\u0430\u0443\u0440\u0430l.com/signin/update",
            "Phishing — Free-Host Random DGA": "https://hidok4f8zl.firebaseapp.com/auth/session",
            "Legitimate — University Portal": "https://www.uni-mainz.de/en/academics",
        }
        col_sel, col_inp = st.columns([1.2, 2.8])
        with col_sel:
            choice = st.selectbox("Quick Test Presets", list(presets.keys()))
        with col_inp:
            default_val = presets[choice] if presets[choice] else "https://www.g00gle-account-verify.com/login"
            url_input = st.text_input("Enter URL to inspect (zero-fetch lexical analysis):", value=default_val)

        if url_input.strip():
            feats = extract_url_features(url_input)
            X_in = pd.DataFrame([feats], columns=FEATURE_NAMES)
            prob_ml = float(stack_model.predict_proba(X_in)[0, 1])
            prob_stack = apply_adversarial_guard(prob_ml, feats)
            is_phish = prob_stack >= custom_thr

            if is_phish:
                st.markdown(
                    f'<div class="verdict-phish">⚠️ HIGH RISK — PHISHING DETECTED '
                    f'(Risk Probability: {prob_stack*100:.2f}% ≥ Threshold {custom_thr*100:.1f}%)</div>',
                    unsafe_allow_html=True
                )
            else:
                st.markdown(
                    f'<div class="verdict-legit">✅ LOW RISK — LEGITIMATE URL '
                    f'(Risk Probability: {prob_stack*100:.2f}% &lt; Threshold {custom_thr*100:.1f}%)</div>',
                    unsafe_allow_html=True
                )

            st.write("")
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Final Risk", f"{prob_stack*100:.1f}%")
            m2.metric("SLD Entropy", f"{feats['sld_entropy']:.2f} b")
            m3.metric("Host Entropy", f"{feats['host_entropy']:.2f} b")
            m4.metric("KL-Div", f"{feats['kl_div_english']:.3f}")
            m5.metric("Squat / IDN", f"{feats['brand_typosquat_score']:.2f} / {int(feats['homoglyph_count'])}")

            col_left, col_right = st.columns([1.15, 1.25])
            with col_left:
                st.subheader("Classifier & Guard Agreement")
                model_rows = []
                for mname, mdl in models.items():
                    p = float(mdl.predict_proba(X_in)[0, 1])
                    thr_m = thresholds[mname] if mname != 'PhishGuard Stacking' else custom_thr
                    model_rows.append({
                        'Model': mname if mname != 'PhishGuard Stacking' else 'Stacking (Base)',
                        'Prob (%)': round(p * 100, 1),
                        'Thr (%)': round(thr_m * 100, 1),
                        'Call': 'PHISHING' if p >= thr_m else 'LEGITIMATE'
                    })
                model_rows.append({
                    'Model': 'PhishGuard + Guard',
                    'Prob (%)': round(prob_stack * 100, 1),
                    'Thr (%)': round(custom_thr * 100, 1),
                    'Call': 'PHISHING' if is_phish else 'LEGITIMATE'
                })
                st.dataframe(pd.DataFrame(model_rows), use_container_width=True, hide_index=True)

                st.subheader("Extracted Feature Vector (24 Signals)")
                feat_view = pd.DataFrame([
                    {'Feature': k, 'Value': round(v, 4)} for k, v in feats.items()
                ])
                st.dataframe(feat_view, use_container_width=True, hide_index=True, height=240)

            with col_right:
                st.subheader("Local Feature Attribution (Median Replacement)")
                exp_df = explain_local_prediction(stack_model, feats, train_medians, FEATURE_NAMES)
                top_exp = exp_df.head(10).iloc[::-1]

                fig, ax = plt.subplots(figsize=(6.2, 4.3), dpi=160)
                bar_cols = ['#dc2626' if v > 0 else '#2563eb' for v in top_exp['Risk Contribution (Δp)']]
                ax.barh(top_exp['Feature'], top_exp['Risk Contribution (Δp)'] * 100, color=bar_cols, height=0.62)
                ax.axvline(0, color='#334155', linewidth=0.9)
                ax.set_xlabel('Change in Phishing Probability (Percentage Points)')
                ax.set_title('Top 10 Features Driving Current Prediction')
                ax.grid(axis='x', linestyle='--', alpha=0.5)
                plt.tight_layout()
                st.pyplot(fig)
                plt.close(fig)

                st.dataframe(exp_df.head(8), use_container_width=True, hide_index=True)

    # ------------------------------------------------------------------
    # TAB 2: ADVERSARIAL STRESS-TESTER
    # ------------------------------------------------------------------
    with tab2:
        st.subheader("Interactive Adversarial Evasion Simulator")
        st.write(
            "Test how structural and information-theoretic features resist attacker evasion techniques "
            "compared to a naive lexical baseline."
        )
        base_url = st.text_input("Base Target URL:", value="https://www.paypal.com/signin")
        attack_type = st.radio(
            "Select Adversarial Perturbation:",
            ["Typosquatting (Leet Swap)", "IDN Cyrillic Homoglyph Injection", "Subdomain Combo-Squatting", "Benign Query Noise"],
            horizontal=True
        )

        if base_url.strip():
            u_clean = base_url.replace('https://', '').replace('http://', '')
            host_part = u_clean.split('/')[0]
            rest_part = u_clean[len(host_part):]

            if attack_type == "Typosquatting (Leet Swap)":
                mutated = 'https://' + host_part.replace('a', '4').replace('o', '0').replace('l', '1').replace('e', '3') + '-verify' + rest_part
            elif attack_type == "IDN Cyrillic Homoglyph Injection":
                repl = {'a': '\u0430', 'e': '\u0435', 'o': '\u043e', 'p': '\u0440', 'c': '\u0441'}
                m_host = ''.join(repl.get(ch, ch) if i % 2 == 0 else ch for i, ch in enumerate(host_part))
                mutated = 'https://' + m_host + rest_part
            elif attack_type == "Subdomain Combo-Squatting":
                mutated = 'https://secure-login.account-verify.' + u_clean
            else:
                mutated = base_url.rstrip('/') + '/search?utm_source=web&token=xk92m4p8q1z7'

            f_orig = extract_url_features(base_url)
            f_mut = extract_url_features(mutated)
            p_orig = apply_adversarial_guard(float(stack_model.predict_proba(pd.DataFrame([f_orig], columns=FEATURE_NAMES))[0, 1]), f_orig)
            p_mut = apply_adversarial_guard(float(stack_model.predict_proba(pd.DataFrame([f_mut], columns=FEATURE_NAMES))[0, 1]), f_mut)

            c1, c2 = st.columns(2)
            with c1:
                st.info(f"**Original URL:** `{base_url}`")
                st.metric("Original Risk Probability", f"{p_orig*100:.2f}%")
            with c2:
                st.warning(f"**Mutated URL:** `{mutated}`")
                st.metric("Post-Attack Risk Probability", f"{p_mut*100:.2f}%", delta=f"{(p_mut - p_orig)*100:+.2f}%")

            folded, h_cnt = normalize_homoglyphs(mutated)
            st.write(f"**Detected Confusable Non-ASCII Characters:** `{h_cnt}` | **ASCII-Folded Form:** `{folded}`")

            if os.path.exists(os.path.join(FIGURES_DIR, 'fig6_adversarial_stress.png')):
                st.image(os.path.join(FIGURES_DIR, 'fig6_adversarial_stress.png'), caption="Held-Out Adversarial Stress-Test Benchmark (400 Phishing / 400 Legitimate URLs)")

    # ------------------------------------------------------------------
    # TAB 3: BENCHMARKS & ABLATION
    # ------------------------------------------------------------------
    with tab3:
        st.subheader("Held-Out Experimental Results (9:1 Imbalanced Benchmark)")
        abl_df = pd.DataFrame(summary['ablation'])
        regime_sel = st.selectbox("Filter Training Regime:", ["All", "Cost-Sensitive", "SMOTE", "Original"])
        view_df = abl_df if regime_sel == "All" else abl_df[abl_df['regime'] == regime_sel]
        st.dataframe(
            view_df[['regime', 'model', 'pr_auc', 'roc_auc', 'f1', 'mcc', 'precision', 'recall', 'brier', 'threshold']].round(4),
            use_container_width=True,
            hide_index=True
        )

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("#### 5-Fold Stratified Cross-Validation (PhishGuard Stacking)")
            cv_rows = [{'Metric': k.upper(), 'Mean': round(v['mean'], 4), 'Std Dev': round(v['std'], 4)} for k, v in summary['cv_summary'].items()]
            st.dataframe(pd.DataFrame(cv_rows), use_container_width=True, hide_index=True)
        with col_b:
            st.markdown("#### McNemar's Paired Significance Test (vs. PhishGuard Stacking)")
            mc_rows = [
                {'Comparison Model': k, 'Stacking Wins (n01)': v['n01'], 'Baseline Wins (n10)': v['n10'], 'Chi2': v['chi2'], 'p-value': f"{v['p_value']:.2e}"}
                for k, v in summary['mcnemar'].items()
            ]
            st.dataframe(pd.DataFrame(mc_rows), use_container_width=True, hide_index=True)

        st.markdown("---")
        g1, g2 = st.columns(2)
        with g1:
            st.image(os.path.join(FIGURES_DIR, 'fig2_pr_roc_curves.png'), caption="Precision–Recall & ROC Curves")
            st.image(os.path.join(FIGURES_DIR, 'fig4_confusion_calibration.png'), caption="Confusion Matrix & Calibration Curve")
        with g2:
            st.image(os.path.join(FIGURES_DIR, 'fig3_imbalance_ablation.png'), caption="3-Regime Class Imbalance Ablation")
            st.image(os.path.join(FIGURES_DIR, 'fig5_feature_importance.png'), caption="Permutation Feature Importance")

    # ------------------------------------------------------------------
    # TAB 4: BATCH CSV SCANNER
    # ------------------------------------------------------------------
    with tab4:
        st.subheader("Batch URL Risk Scoring")
        uploaded = st.file_uploader("Upload CSV with a `URL` column", type=['csv'])
        if uploaded is not None:
            batch_df = pd.read_csv(uploaded)
        elif os.path.exists(SAMPLE_PATH):
            st.caption("No CSV uploaded — previewing 25 random URLs from the PhiUSIIL held-out benchmark.")
            batch_df = pd.read_csv(SAMPLE_PATH).sample(n=25, random_state=42)
        else:
            batch_df = pd.DataFrame({'URL': []})

        if 'URL' in batch_df.columns and len(batch_df) > 0:
            feats_list = [extract_url_features(str(u)) for u in batch_df['URL'].head(500)]
            X_b = pd.DataFrame(feats_list, columns=FEATURE_NAMES)
            probs_raw = stack_model.predict_proba(X_b)[:, 1]
            probs = np.array([apply_adversarial_guard(p, fd) for p, fd in zip(probs_raw, feats_list)])
            res_df = pd.DataFrame({
                'URL': batch_df['URL'].head(500).values,
                'Risk_Probability': np.round(probs, 4),
                'Predicted_Label': ['PHISHING' if p >= custom_thr else 'LEGITIMATE' for p in probs],
                'Host_Entropy': np.round(X_b['host_entropy'].values, 3),
                'KL_Div_English': np.round(X_b['kl_div_english'].values, 3),
                'Typosquat_Score': np.round(X_b['brand_typosquat_score'].values, 3),
            })
            st.dataframe(res_df, use_container_width=True, hide_index=True)
            st.download_button(
                "Download Scored CSV",
                res_df.to_csv(index=False).encode('utf-8'),
                file_name="phishguard_batch_results.csv",
                mime="text/csv"
            )


if __name__ == '__main__':
    main()
