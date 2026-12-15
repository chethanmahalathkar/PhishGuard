# PhishGuard: Imbalance-Aware Phishing URL & Malicious Domain Detector

**Course:** Machine Learning (`24AD51`)  
**Department:** Artificial Intelligence and Data Science, Ramaiah Institute of Technology (Autonomous Institute, Affiliated to VTU), Bengaluru  
**Author:** Chethan M J (`1MS22AD019`)  
**Faculty In-Charge:** Dr. Sowmya BJ  

## Overview

PhishGuard is a zero-fetch, scheme-agnostic phishing URL detection framework designed for realistic imbalanced traffic (9:1 legitimate-to-phishing ratio). It combines:

1. **Leakage-Free Domain Feature Engineering (`features.py`):** 24 host-level signals spanning information theory (Shannon entropy $H(\text{host})$, SLD entropy, Kullback–Leibler divergence against English character frequencies, vowel–consonant entropy, character continuation rate), structural domain topology, and adversarial spoofing cues (IDN homoglyph count, Punycode flags, brand typosquatting similarity).
2. **Collection-Bias Leakage Auditing:** Audits and excludes protocol-scheme (`is_https`) and homepage-path (`path_len`) confounders identified via two-sample Kolmogorov–Smirnov tests ($D_{KS} > 0.54$).
3. **Imbalance-Aware Cost-Sensitive Stacking (`train_pipeline.py`):** Benchmarks Logistic Regression, Random Forest, XGBoost, LightGBM, and a calibrated Stacking Ensemble across `Original`, `SMOTE`, and `Cost-Sensitive` training regimes using domain-grouped splits.
4. **Interactive Streamlit Web Application (`app.py`):** Provides live single-URL risk scoring, median-replacement local feature attribution, an interactive adversarial evasion simulator, full experimental benchmarks, and batch CSV scoring.

## Quick Start

To launch the interactive dashboard immediately using the included pre-trained ensemble bundle (`models/phishguard_bundle.joblib`):

```bash
pip install -r requirements.txt
streamlit run app.py
```

To retrain all models and regenerate benchmarks from scratch, download `PhiUSIIL_Phishing_URL_Dataset.csv` (UCI ML Repository Dataset ID 967) into `data/` and run:

```bash
python train_pipeline.py
```

## Project Structure

- `features.py` — 24 scheme- and path-invariant information-theoretic, lexical, and adversarial URL feature extractors + hybrid adversarial probability guard.
- `train_pipeline.py` — End-to-end training, 3-regime class-imbalance ablation, 5-fold stratified CV, McNemar paired significance testing, adversarial stress-testing, and figure generation.
- `app.py` & `.streamlit/config.toml` — Interactive light-themed Streamlit dashboard for live demonstrations.
- `make_arch_diagram.py` & `build_ml_report_docx.py` — Scripts for generating the 300-DPI architecture diagram and formatted RIT `.docx` technical report.
- `models/` — Saved model bundle (`phishguard_bundle.joblib`) and verified evaluation JSON (`metrics_summary.json`).
- `figures/` — High-DPI (300 DPI) architecture, evaluation, and application screenshots.
- `report/` — Final Machine Learning (`24AD51`) technical project report (`PhishGuard_ML_Project_Report_Chethan_1MS22AD019.docx` and `.pdf`).
