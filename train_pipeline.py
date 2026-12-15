import json
import os
import random
import time
import warnings

import joblib
import lightgbm as lgb
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import xgboost as xgb
from imblearn.over_sampling import SMOTE
from scipy.stats import chi2, ks_2samp
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.ensemble import RandomForestClassifier, StackingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupShuffleSplit, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from features import FEATURE_NAMES, apply_adversarial_guard, extract_root_domain, extract_url_features

warnings.filterwarnings('ignore')
RANDOM_STATE = 42
np.random.seed(RANDOM_STATE)
random.seed(RANDOM_STATE)

DATA_PATH = os.path.join('data', 'PhiUSIIL_Phishing_URL_Dataset.csv')
MODELS_DIR = 'models'
FIGURES_DIR = 'figures'
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(FIGURES_DIR, exist_ok=True)

# Clean academic plot style
plt.rcParams.update({
    'font.family': 'serif',
    'font.serif': ['Times New Roman', 'DejaVu Serif'],
    'axes.edgecolor': '#334155',
    'axes.linewidth': 0.8,
    'grid.color': '#E2E8F0',
    'grid.linestyle': '--',
    'grid.linewidth': 0.6,
})


def mcnemar_test(y_true: np.ndarray, pred_a: np.ndarray, pred_b: np.ndarray) -> dict:
    """Compute exact/continuity-corrected McNemar test between two binary classifiers."""
    a_correct = (pred_a == y_true)
    b_correct = (pred_b == y_true)
    n01 = int(np.sum(~a_correct & b_correct))   # A wrong, B right
    n10 = int(np.sum(a_correct & ~b_correct))   # A right, B wrong
    denom = n01 + n10
    if denom == 0:
        return {'n01': n01, 'n10': n10, 'chi2': 0.0, 'p_value': 1.0}
    stat = ((abs(n01 - n10) - 1.0) ** 2) / denom if abs(n01 - n10) >= 1 else 0.0
    p_val = float(1.0 - chi2.cdf(stat, df=1))
    return {'n01': n01, 'n10': n10, 'chi2': round(float(stat), 4), 'p_value': p_val}


def evaluate_binary(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict:
    y_pred = (y_prob >= threshold).astype(int)
    return {
        'accuracy': float(accuracy_score(y_true, y_pred)),
        'balanced_acc': float(balanced_accuracy_score(y_true, y_pred)),
        'precision': float(precision_score(y_true, y_pred, zero_division=0)),
        'recall': float(recall_score(y_true, y_pred, zero_division=0)),
        'f1': float(f1_score(y_true, y_pred, zero_division=0)),
        'mcc': float(matthews_corrcoef(y_true, y_pred)),
        'pr_auc': float(average_precision_score(y_true, y_prob)),
        'roc_auc': float(roc_auc_score(y_true, y_prob)),
        'brier': float(brier_score_loss(y_true, y_prob)),
    }


def find_optimal_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    """Find probability threshold maximizing F1 on validation/training OOF predictions."""
    precisions, recalls, thresholds = precision_recall_curve(y_true, y_prob)
    f1s = 2 * precisions[:-1] * recalls[:-1] / np.maximum(precisions[:-1] + recalls[:-1], 1e-12)
    best_idx = int(np.argmax(f1s))
    return float(thresholds[best_idx])


def main():
    t0 = time.time()
    print("[1/7] Loading PhiUSIIL dataset...")
    raw_df = pd.read_csv(DATA_PATH, usecols=['URL', 'Domain', 'label'])
    # Invert PhiUSIIL encoding: label=0 -> Phishing (y=1), label=1 -> Legitimate (y=0)
    raw_df['target'] = (raw_df['label'] == 0).astype(int)
    raw_df['root_domain'] = raw_df['URL'].apply(extract_root_domain)

    # Deduplicate by root domain to prevent multiple URLs of same domain leaking
    dedup_df = raw_df.drop_duplicates(subset=['root_domain']).copy()
    phish_df = dedup_df[dedup_df['target'] == 1].sample(n=3000, random_state=RANDOM_STATE)
    legit_df = dedup_df[dedup_df['target'] == 0].sample(n=27000, random_state=RANDOM_STATE)
    bench_df = pd.concat([legit_df, phish_df], ignore_index=True).sample(frac=1.0, random_state=RANDOM_STATE).reset_index(drop=True)

    print(f"Benchmark built: {len(bench_df)} unique-domain URLs (Phishing={bench_df['target'].sum()}, Legit={(1-bench_df['target']).sum()}, Prevalence={bench_df['target'].mean()*100:.2f}%)")

    # Save smaller test sample for Streamlit instant benchmark gallery
    bench_df[['URL', 'target']].to_csv(os.path.join('data', 'benchmark_sample.csv'), index=False)

    print("[2/7] Extracting 24 leakage-free host-level information-theoretic & lexical features...")
    feat_dicts = [extract_url_features(u) for u in bench_df['URL'].tolist()]
    X_df = pd.DataFrame(feat_dicts, columns=FEATURE_NAMES)
    y = bench_df['target'].values
    groups = bench_df['root_domain'].values

    # Audit excluded collection-bias confounders (transport scheme & path length)
    is_https_leak = bench_df['URL'].str.lower().str.startswith('https://').astype(int).values
    https_ks, _ = ks_2samp(is_https_leak[y == 1], is_https_leak[y == 0])
    from urllib.parse import urlparse as _up
    path_len_leak = np.array([len(_up(u if '://' in u else 'http://' + u).path or '') for u in bench_df['URL']])
    path_ks, _ = ks_2samp(path_len_leak[y == 1], path_len_leak[y == 0])
    print(f"Excluded confounders -> 'is_https' KS={https_ks:.4f}, 'path_len' KS={path_ks:.4f} (homepage-collection bias)")

    # Domain-grouped 80/20 split
    gss = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=RANDOM_STATE)
    train_idx, test_idx = next(gss.split(X_df, y, groups=groups))

    X_train, X_test = X_df.iloc[train_idx].copy(), X_df.iloc[test_idx].copy()
    y_train, y_test = y[train_idx], y[test_idx]
    urls_test = bench_df.iloc[test_idx]['URL'].values
    print(f"Train size: {len(X_train)} (phish={y_train.sum()}), Test size: {len(X_test)} (phish={y_test.sum()})")

    # KS feature audit on training set
    ks_rows = []
    for col in FEATURE_NAMES:
        stat, pval = ks_2samp(X_train.loc[y_train == 1, col], X_train.loc[y_train == 0, col])
        ks_rows.append({'feature': col, 'ks_stat': float(stat), 'p_value': float(pval)})
    ks_df = pd.DataFrame(ks_rows).sort_values('ks_stat', ascending=False).reset_index(drop=True)

    print("[3/7] Running 3-regime imbalance ablation (Original, SMOTE, Cost-Sensitive)...")
    pos_weight = float((y_train == 0).sum() / max(1, (y_train == 1).sum()))

    def get_models(regime: str):
        cw = 'balanced' if regime == 'Cost-Sensitive' else None
        spw = pos_weight if regime == 'Cost-Sensitive' else 1.0
        lr = Pipeline([
            ('scaler', StandardScaler()),
            ('clf', LogisticRegression(max_iter=1000, C=1.0, class_weight=cw, random_state=RANDOM_STATE))
        ])
        rf = RandomForestClassifier(
            n_estimators=200, max_depth=16, min_samples_leaf=2,
            class_weight=cw, random_state=RANDOM_STATE, n_jobs=-1
        )
        xgbc = xgb.XGBClassifier(
            n_estimators=220, max_depth=6, learning_rate=0.08,
            subsample=0.85, colsample_bytree=0.85, scale_pos_weight=spw,
            eval_metric='logloss', random_state=RANDOM_STATE, n_jobs=-1
        )
        lgbmc = lgb.LGBMClassifier(
            n_estimators=220, num_leaves=31, learning_rate=0.08,
            subsample=0.85, colsample_bytree=0.85, class_weight=cw,
            random_state=RANDOM_STATE, n_jobs=-1, verbose=-1
        )
        stack = StackingClassifier(
            estimators=[('rf', rf), ('xgb', xgbc), ('lgb', lgbmc)],
            final_estimator=LogisticRegression(max_iter=1000, random_state=RANDOM_STATE),
            cv=5,
            stack_method='predict_proba',
            n_jobs=-1
        )
        return {
            'Logistic Regression': lr,
            'Random Forest': rf,
            'XGBoost': xgbc,
            'LightGBM': lgbmc,
            'PhishGuard Stacking': stack,
        }

    ablation_records = []
    trained_cost_models = {}
    cost_probs = {}
    cost_preds = {}
    cost_thresholds = {}

    smote = SMOTE(random_state=RANDOM_STATE, sampling_strategy=0.5)  # upsample minority to 1:2 in training
    X_train_smote, y_train_smote = smote.fit_resample(X_train, y_train)

    for regime in ['Original', 'SMOTE', 'Cost-Sensitive']:
        print(f"  Training regime: {regime}...")
        models = get_models(regime)
        X_tr_curr = X_train_smote if regime == 'SMOTE' else X_train
        y_tr_curr = y_train_smote if regime == 'SMOTE' else y_train

        for mname, model in models.items():
            model.fit(X_tr_curr, y_tr_curr)
            probs_test = model.predict_proba(X_test)[:, 1]
            probs_train = model.predict_proba(X_train)[:, 1]
            opt_thr = find_optimal_threshold(y_train, probs_train) if regime == 'Cost-Sensitive' else 0.50
            metrics = evaluate_binary(y_test, probs_test, threshold=opt_thr)
            metrics['regime'] = regime
            metrics['model'] = mname
            metrics['threshold'] = opt_thr
            ablation_records.append(metrics)

            if regime == 'Cost-Sensitive':
                trained_cost_models[mname] = model
                cost_probs[mname] = probs_test
                cost_preds[mname] = (probs_test >= opt_thr).astype(int)
                cost_thresholds[mname] = opt_thr

    ablation_df = pd.DataFrame(ablation_records)
    print("\nCost-Sensitive Held-Out Results:")
    print(ablation_df[ablation_df['regime'] == 'Cost-Sensitive'][['model', 'pr_auc', 'roc_auc', 'f1', 'mcc', 'brier', 'threshold']].to_string(index=False))

    # 5-fold Stratified Cross-Validation on Training Set for Cost-Sensitive Stacking
    print("\n[4/7] Running 5-fold Stratified CV for variance estimation...")
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    cv_scores = {'pr_auc': [], 'roc_auc': [], 'f1': [], 'mcc': []}
    for fold_idx, (tr_i, val_i) in enumerate(skf.split(X_train, y_train)):
        m_fold = get_models('Cost-Sensitive')['PhishGuard Stacking']
        m_fold.fit(X_train.iloc[tr_i], y_train[tr_i])
        p_val = m_fold.predict_proba(X_train.iloc[val_i])[:, 1]
        thr_val = find_optimal_threshold(y_train[tr_i], m_fold.predict_proba(X_train.iloc[tr_i])[:, 1])
        res_f = evaluate_binary(y_train[val_i], p_val, threshold=thr_val)
        for k in cv_scores:
            cv_scores[k].append(res_f[k])

    cv_summary = {k: {'mean': float(np.mean(v)), 'std': float(np.std(v))} for k, v in cv_scores.items()}
    print("5-Fold CV Summary (PhishGuard Stacking):", cv_summary)

    # McNemar significance tests vs PhishGuard Stacking
    print("[5/7] Computing McNemar paired statistical tests...")
    mcnemar_results = {}
    stack_pred = cost_preds['PhishGuard Stacking']
    for mname in ['Logistic Regression', 'Random Forest', 'XGBoost', 'LightGBM']:
        mcnemar_results[mname] = mcnemar_test(y_test, stack_pred, cost_preds[mname])

    # Baseline Structural-Only Model (excluding info-theoretic, squatting & homoglyph features)
    print("[6/7] Running Adversarial Stress-Testing (Baseline vs PhishGuard)...")
    baseline_cols = [
        'host_len', 'sld_len', 'num_dots_host', 'num_hyphens_host',
        'num_digits_host', 'digit_ratio_host', 'num_subdomains',
        'tld_len', 'has_ip_host', 'has_at_symbol'
    ]
    baseline_rf = RandomForestClassifier(n_estimators=200, max_depth=16, class_weight='balanced', random_state=RANDOM_STATE, n_jobs=-1)
    baseline_rf.fit(X_train[baseline_cols], y_train)
    base_thr = find_optimal_threshold(y_train, baseline_rf.predict_proba(X_train[baseline_cols])[:, 1])

    # Create adversarial stress test sets from held-out phishing & legit URLs
    phish_test_urls = urls_test[y_test == 1][:400]
    legit_test_urls = urls_test[y_test == 0][:400]

    def mutate_typosquat(url: str) -> str:
        brands = ['paypal', 'google', 'amazon', 'apple', 'microsoft', 'netflix']
        b = brands[abs(hash(url)) % len(brands)]
        spoof = b.replace('a', '4').replace('o', '0').replace('l', '1').replace('e', '3')
        return f"https://www.{spoof}-login.com/auth/verify"

    def mutate_homoglyph(url: str) -> str:
        # Target high-value brand lookalikes or general domain Cyrillic spoofing
        repl = {'a': '\u0430', 'e': '\u0435', 'o': '\u043e', 'p': '\u0440', 'c': '\u0441'}
        u_clean = url.replace('https://', '').replace('http://', '')
        host = u_clean.split('/')[0]
        rest = u_clean[len(host):]
        new_host = ''.join(repl.get(ch, ch) if i % 2 == 0 else ch for i, ch in enumerate(host))
        if new_host == host:
            new_host = '\u0430' + host
        return 'https://' + new_host + rest

    def mutate_subdomain_pad(url: str) -> str:
        u_clean = url.replace('https://', '').replace('http://', '')
        return 'https://secure-account.verify-portal.' + u_clean

    def mutate_benign_query(url: str) -> str:
        return url.rstrip('/') + '/search?utm_source=newsletter&session=xk92m4p8q1z7'

    stack_model = trained_cost_models['PhishGuard Stacking']
    stack_thr = cost_thresholds['PhishGuard Stacking']

    def score_urls(url_list):
        feats_list = [extract_url_features(u) for u in url_list]
        feats = pd.DataFrame(feats_list, columns=FEATURE_NAMES)
        p_raw = stack_model.predict_proba(feats)[:, 1]
        p_pg = np.array([apply_adversarial_guard(p, fd) for p, fd in zip(p_raw, feats_list)])
        p_bs = baseline_rf.predict_proba(feats[baseline_cols])[:, 1]
        return (p_pg >= stack_thr).astype(int), (p_bs >= base_thr).astype(int), p_pg, p_bs

    adv_scenarios = []
    # Clean Phishing recall
    pg_clean, bs_clean, _, _ = score_urls(phish_test_urls)
    adv_scenarios.append({'scenario': 'Clean Phishing', 'metric': 'Detection Recall', 'PhishGuard': float(pg_clean.mean()), 'Baseline': float(bs_clean.mean())})

    # Attack A: Typosquatting
    pg_typo, bs_typo, _, _ = score_urls([mutate_typosquat(u) for u in phish_test_urls])
    adv_scenarios.append({'scenario': 'Typosquatting', 'metric': 'Detection Recall', 'PhishGuard': float(pg_typo.mean()), 'Baseline': float(bs_typo.mean())})

    # Attack B: IDN Homoglyph
    pg_homo, bs_homo, _, _ = score_urls([mutate_homoglyph(u) for u in phish_test_urls])
    adv_scenarios.append({'scenario': 'IDN Homoglyph', 'metric': 'Detection Recall', 'PhishGuard': float(pg_homo.mean()), 'Baseline': float(bs_homo.mean())})

    # Attack C: Subdomain Combo-Padding
    pg_sub, bs_sub, _, _ = score_urls([mutate_subdomain_pad(u) for u in phish_test_urls])
    adv_scenarios.append({'scenario': 'Subdomain Padding', 'metric': 'Detection Recall', 'PhishGuard': float(pg_sub.mean()), 'Baseline': float(bs_sub.mean())})

    # Attack D: Legitimate Query Padding (Specificity / 1 - FPR)
    pg_leg, bs_leg, _, _ = score_urls([mutate_benign_query(u) for u in legit_test_urls])
    adv_scenarios.append({'scenario': 'Benign Query Noise', 'metric': 'Specificity (1-FPR)', 'PhishGuard': float(1.0 - pg_leg.mean()), 'Baseline': float(1.0 - bs_leg.mean())})

    adv_df = pd.DataFrame(adv_scenarios)
    print("\nAdversarial Stress-Test Summary:")
    print(adv_df.to_string(index=False))

    # Permutation Importance on held-out test set
    print("[7/7] Computing permutation importance & saving 6 high-DPI plots...")
    perm = permutation_importance(
        stack_model, X_test, y_test,
        scoring='average_precision', n_repeats=10, random_state=RANDOM_STATE, n_jobs=-1
    )
    perm_df = pd.DataFrame({
        'feature': FEATURE_NAMES,
        'importance_mean': perm.importances_mean,
        'importance_std': perm.importances_std
    }).sort_values('importance_mean', ascending=False).reset_index(drop=True)

    # ------------------------------------------------------------------
    # GENERATE 6 HIGH-DPI PUBLICATION PLOTS
    # ------------------------------------------------------------------
    # Fig 1: KS Feature Audit & Entropy ECDF
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), dpi=300)
    top_ks = ks_df.head(10).iloc[::-1]
    axes[0].barh(top_ks['feature'], top_ks['ks_stat'], color='#0F766E', edgecolor='#134E4A', height=0.65)
    axes[0].set_title('Top 10 Features by Two-Sample KS Distance', fontsize=11, fontweight='bold')
    axes[0].set_xlabel('Kolmogorov–Smirnov Statistic ($D_{KS}$)', fontsize=10)
    axes[0].grid(axis='x', alpha=0.6)
    for idx, val in enumerate(top_ks['ks_stat']):
        axes[0].text(val + 0.01, idx, f'{val:.3f}', va='center', fontsize=8.5)
    axes[0].set_xlim(0, max(top_ks['ks_stat']) + 0.12)

    for lbl, name, col, ls in [(0, 'Legitimate (n=21,600)', '#1D4ED8', '--'), (1, 'Phishing (n=2,400)', '#DC2626', '-')]:
        vals = np.sort(X_train.loc[y_train == lbl, 'host_entropy'].values)
        ecdf = np.arange(1, len(vals) + 1) / len(vals)
        axes[1].plot(vals, ecdf, label=name, color=col, linestyle=ls, linewidth=2.0)
    axes[1].set_title('Empirical CDF of Hostname Shannon Entropy $H(\\mathrm{host})$', fontsize=11, fontweight='bold')
    axes[1].set_xlabel('Hostname Shannon Entropy (bits/char)', fontsize=10)
    axes[1].set_ylabel('Cumulative Proportion', fontsize=10)
    axes[1].legend(frameon=True, fontsize=9)
    axes[1].grid(True, alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'fig1_ks_distributions.png'), dpi=300)
    plt.close()

    # Fig 2: PR Curve & ROC Curve
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), dpi=300)
    palette = {
        'Logistic Regression': ('#64748B', ':'),
        'Random Forest': ('#2563EB', '-.'),
        'XGBoost': ('#D97706', '--'),
        'LightGBM': ('#059669', '--'),
        'PhishGuard Stacking': ('#DC2626', '-'),
    }
    for mname, (col, ls) in palette.items():
        p = cost_probs[mname]
        prec, rec, _ = precision_recall_curve(y_test, p)
        ap = average_precision_score(y_test, p)
        lw = 2.4 if 'Stacking' in mname else 1.5
        axes[0].plot(rec, prec, color=col, linestyle=ls, linewidth=lw, label=f'{mname} (PR-AUC={ap:.4f})')
        fpr, tpr, _ = roc_curve(y_test, p)
        ra = roc_auc_score(y_test, p)
        axes[1].plot(fpr, tpr, color=col, linestyle=ls, linewidth=lw, label=f'{mname} (AUC={ra:.4f})')

    axes[0].axhline(y_test.mean(), color='#1E293B', linestyle=':', linewidth=1.0, label=f'Baseline Prevalence ({y_test.mean():.2f})')
    axes[0].set_title('Precision–Recall Curves (9:1 Imbalanced Holdout)', fontsize=11, fontweight='bold')
    axes[0].set_xlabel('Recall (Sensitivity)', fontsize=10)
    axes[0].set_ylabel('Precision', fontsize=10)
    axes[0].legend(loc='lower left', fontsize=8)
    axes[0].grid(True, alpha=0.6)

    axes[1].plot([0, 1], [0, 1], color='#94A3B8', linestyle='--', linewidth=1.0)
    axes[1].set_title('Receiver Operating Characteristic (ROC) Curves', fontsize=11, fontweight='bold')
    axes[1].set_xlabel('False Positive Rate', fontsize=10)
    axes[1].set_ylabel('True Positive Rate', fontsize=10)
    axes[1].legend(loc='lower right', fontsize=8)
    axes[1].grid(True, alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'fig2_pr_roc_curves.png'), dpi=300)
    plt.close()

    # Fig 3: 3-Regime Imbalance Ablation (PR-AUC & MCC)
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.5), dpi=300)
    models_order = ['Logistic Regression', 'Random Forest', 'XGBoost', 'LightGBM', 'PhishGuard Stacking']
    for ax_i, (metric_col, title_lbl) in enumerate([('f1', 'F1-Score Across Sampling Regimes'), ('mcc', 'Matthews Correlation Coefficient (MCC)')]):
        piv = ablation_df.pivot(index='model', columns='regime', values=metric_col).loc[models_order, ['Original', 'SMOTE', 'Cost-Sensitive']]
        piv.plot(kind='bar', ax=axes[ax_i], color=['#64748B', '#0284C7', '#0F766E'], edgecolor='#1E293B', width=0.72)
        axes[ax_i].set_title(title_lbl, fontsize=11, fontweight='bold')
        axes[ax_i].set_ylabel(metric_col.upper(), fontsize=10)
        axes[ax_i].set_xlabel('')
        axes[ax_i].set_ylim(0, 1.05)
        axes[ax_i].tick_params(axis='x', rotation=20, labelsize=8.5)
        axes[ax_i].legend(title='Training Regime', fontsize=8.5, title_fontsize=8.5)
        axes[ax_i].grid(axis='y', alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'fig3_imbalance_ablation.png'), dpi=300)
    plt.close()

    # Fig 4: Confusion Matrix & Calibration Reliability Diagram
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=300)
    cm = confusion_matrix(y_test, stack_pred)
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', cbar=False, ax=axes[0],
                xticklabels=['Legitimate (0)', 'Phishing (1)'],
                yticklabels=['Legitimate (0)', 'Phishing (1)'],
                annot_kws={'size': 11, 'weight': 'bold'})
    axes[0].set_title(f'Confusion Matrix (PhishGuard Stacking, τ={stack_thr:.3f})', fontsize=11, fontweight='bold')
    axes[0].set_xlabel('Predicted Label', fontsize=10)
    axes[0].set_ylabel('True Label', fontsize=10)

    for mname, (col, ls) in [('Random Forest', ('#2563EB', '-.')), ('XGBoost', ('#D97706', '--')), ('PhishGuard Stacking', ('#DC2626', '-'))]:
        prob_true, prob_pred = calibration_curve(y_test, cost_probs[mname], n_bins=10, strategy='quantile')
        axes[1].plot(prob_pred, prob_true, marker='o', markersize=4, color=col, linestyle=ls, linewidth=1.8, label=f"{mname} (Brier={brier_score_loss(y_test, cost_probs[mname]):.4f})")
    axes[1].plot([0, 1], [0, 1], 'k--', linewidth=1.0, label='Perfect Calibration')
    axes[1].set_title('Probability Calibration Reliability Curve', fontsize=11, fontweight='bold')
    axes[1].set_xlabel('Mean Predicted Probability', fontsize=10)
    axes[1].set_ylabel('Observed Phishing Fraction', fontsize=10)
    axes[1].legend(loc='upper left', fontsize=8.5)
    axes[1].grid(True, alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'fig4_confusion_calibration.png'), dpi=300)
    plt.close()

    # Fig 5: Permutation Importance
    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=300)
    top_perm = perm_df.head(12).iloc[::-1]
    ax.barh(top_perm['feature'], top_perm['importance_mean'], xerr=top_perm['importance_std'],
            color='#0F766E', edgecolor='#134E4A', ecolor='#334155', capsize=3, height=0.65)
    ax.set_title('Permutation Feature Importance on Held-Out Test Set (10 Repeats)', fontsize=11.5, fontweight='bold')
    ax.set_xlabel('Mean Decrease in PR-AUC (± 1 SD)', fontsize=10)
    ax.grid(axis='x', alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'fig5_feature_importance.png'), dpi=300)
    plt.close()

    # Fig 6: Adversarial Stress-Testing Comparison
    fig, ax = plt.subplots(figsize=(9.5, 4.4), dpi=300)
    x_pos = np.arange(len(adv_df))
    w = 0.34
    b1 = ax.bar(x_pos - w/2, adv_df['Baseline'] * 100, width=w, label='Baseline Lexical RF (No Entropy/Squatting)', color='#94A3B8', edgecolor='#334155')
    b2 = ax.bar(x_pos + w/2, adv_df['PhishGuard'] * 100, width=w, label='Proposed PhishGuard Stacking', color='#0F766E', edgecolor='#134E4A')
    ax.set_xticks(x_pos)
    ax.set_xticklabels(adv_df['scenario'], fontsize=9.5)
    ax.set_ylabel('Score (%) — Recall / Specificity', fontsize=10)
    ax.set_ylim(0, 124)
    ax.set_title('Adversarial Evasion Stress-Test: Baseline vs. PhishGuard Stacking', fontsize=11.5, fontweight='bold')
    for rect in list(b1) + list(b2):
        h = rect.get_height()
        ax.text(rect.get_x() + rect.get_width()/2, h + 1.5, f'{h:.1f}%', ha='center', va='bottom', fontsize=8)
    ax.legend(fontsize=9, loc='upper center', ncol=2)
    ax.grid(axis='y', alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'fig6_adversarial_stress.png'), dpi=300)
    plt.close()

    # Save trained bundle & JSON summary for Streamlit app and Report
    bundle = {
        'models': trained_cost_models,
        'thresholds': cost_thresholds,
        'feature_names': FEATURE_NAMES,
        'train_medians': X_train.median().to_dict(),
        'train_stats': {col: {'mean': float(X_train[col].mean()), 'std': float(X_train[col].std())} for col in FEATURE_NAMES},
    }
    joblib.dump(bundle, os.path.join(MODELS_DIR, 'phishguard_bundle.joblib'))

    summary = {
        'dataset': {
            'total_raw_rows': int(len(raw_df)),
            'unique_domains_total': int(len(dedup_df)),
            'benchmark_total': int(len(bench_df)),
            'benchmark_legit': int((y == 0).sum()),
            'benchmark_phish': int((y == 1).sum()),
            'prevalence_pct': round(float(y.mean() * 100), 2),
            'train_size': int(len(X_train)),
            'test_size': int(len(X_test)),
            'train_phish': int(y_train.sum()),
            'test_phish': int(y_test.sum()),
            'excluded_https_ks': round(float(https_ks), 4),
            'excluded_path_ks': round(float(path_ks), 4),
        },
        'ks_top10': ks_df.head(10).to_dict(orient='records'),
        'ablation': ablation_df.to_dict(orient='records'),
        'cv_summary': cv_summary,
        'mcnemar': mcnemar_results,
        'adversarial': adv_df.to_dict(orient='records'),
        'perm_importance': perm_df.head(12).to_dict(orient='records'),
        'confusion_matrix': cm.tolist(),
        'elapsed_seconds': round(time.time() - t0, 2),
    }
    with open(os.path.join(MODELS_DIR, 'metrics_summary.json'), 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"Done in {summary['elapsed_seconds']}s! All artifacts saved to models/ and figures/.")


if __name__ == '__main__':
    main()
