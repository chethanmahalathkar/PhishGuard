import math
import re
from collections import Counter
from difflib import SequenceMatcher
from urllib.parse import urlparse

# Standard English letter frequency distribution (normalized a-z)
ENGLISH_FREQ = {
    'a': 0.08167, 'b': 0.01492, 'c': 0.02782, 'd': 0.04253, 'e': 0.12702,
    'f': 0.02228, 'g': 0.02015, 'h': 0.06094, 'i': 0.06966, 'j': 0.00153,
    'k': 0.00772, 'l': 0.04025, 'm': 0.02406, 'n': 0.06749, 'o': 0.07507,
    'p': 0.01929, 'q': 0.00095, 'r': 0.05987, 's': 0.06327, 't': 0.09056,
    'u': 0.02758, 'v': 0.00978, 'w': 0.02360, 'x': 0.00150, 'y': 0.01974,
    'z': 0.00074
}

SUSPICIOUS_TOKENS = (
    'login', 'signin', 'verify', 'secure', 'account', 'update', 'confirm',
    'banking', 'wallet', 'paypal', 'support', 'billing', 'auth', 'recover',
    'unlock', 'suspend', 'password', 'credential', 'webscr', 'service'
)

TARGET_BRANDS = (
    'google', 'paypal', 'amazon', 'microsoft', 'apple', 'netflix', 'facebook',
    'instagram', 'chase', 'wellsfargo', 'binance', 'coinbase', 'github',
    'dropbox', 'adobe', 'linkedin', 'icloud', 'fedex', 'citibank', 'hdfcbank'
)

FREE_HOST_SUFFIXES = (
    'firebaseapp.com', 'web.app', 'weeblysite.com', 'blogspot.com',
    'github.io', 'netlify.app', 'pages.dev', 'xsph.ru', '000webhostapp.com',
    'herokuapp.com', 'vercel.app', 'workers.dev', 'duckdns.org', 'lima-city.de',
    'wixsite.com', 'weebly.com', 'ipfs.io', 'bit.ly', 'tinyurl.com', 't.co'
)

ABUSE_TLDS = {'gq', 'tk', 'ml', 'ga', 'cf', 'xyz', 'top', 'club', 'ru', 'pw', 'cc', 'buzz', 'icu', 'work'}

HOMOGLYPH_MAP = {
    '\u0430': 'a', '\u0435': 'e', '\u043e': 'o', '\u0440': 'p', '\u0441': 'c',
    '\u0443': 'y', '\u0445': 'x', '\u0456': 'i', '\u0455': 's', '\u0458': 'j',
    '\u04bb': 'h', '\u0410': 'A', '\u0412': 'B', '\u0415': 'E', '\u041a': 'K',
    '\u041c': 'M', '\u041d': 'H', '\u041e': 'O', '\u0420': 'P', '\u0421': 'C',
    '\u0422': 'T', '\u0425': 'X', '\u03b1': 'a', '\u03bf': 'o', '\u03c1': 'p',
    '\u03b5': 'e', '\u03b9': 'i', '\u03ba': 'k', '\u03bd': 'v', '\u0131': 'i',
    '\u200b': '',  '\u200c': '',  '\u200d': '',  '\ufeff': ''
}

IPV4_RE = re.compile(r'^(?:\d{1,3}\.){3}\d{1,3}$')
VOWELS = set('aeiou')


def shannon_entropy(text: str) -> float:
    """Compute Shannon character entropy H(X) in bits per character."""
    if not text:
        return 0.0
    n = len(text)
    counts = Counter(text)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def kl_divergence_english(text: str, eps: float = 0.5) -> float:
    """Compute D_KL(P_text || Q_English) over lowercase a-z characters with Jeffreys-Laplace smoothing."""
    letters = [ch for ch in text.lower() if 'a' <= ch <= 'z']
    if not letters:
        return 3.0
    n = len(letters)
    counts = Counter(letters)
    vocab_size = 26
    total_p = n + eps * vocab_size
    kl = 0.0
    for ch, q_prob in ENGLISH_FREQ.items():
        p_prob = (counts.get(ch, 0) + eps) / total_p
        kl += p_prob * math.log2(p_prob / q_prob)
    return float(max(0.0, kl))


def vowel_consonant_entropy(host: str) -> float:
    """Compute Shannon entropy of vowel/consonant distribution in hostname."""
    alpha_chars = [ch for ch in host.lower() if 'a' <= ch <= 'z']
    if not alpha_chars:
        return 0.0
    classes = ['V' if ch in VOWELS else 'C' for ch in alpha_chars]
    return shannon_entropy(''.join(classes))


def max_consonant_run(text: str) -> int:
    """Longest consecutive consonant run (DGA strings exhibit long consonant clusters)."""
    best, curr = 0, 0
    for ch in text.lower():
        if 'a' <= ch <= 'z' and ch not in VOWELS:
            curr += 1
            if curr > best:
                best = curr
        else:
            curr = 0
    return best


def char_continuation_rate(text: str) -> float:
    """Max contiguous length of alpha, digit, or symbol class normalized by string length."""
    if not text:
        return 0.0
    def cls(ch):
        if ch.isalpha(): return 'A'
        if ch.isdigit(): return 'D'
        return 'S'
    max_run = 1
    curr_run = 1
    prev_cls = cls(text[0])
    for ch in text[1:]:
        c = cls(ch)
        if c == prev_cls:
            curr_run += 1
            if curr_run > max_run:
                max_run = curr_run
        else:
            prev_cls = c
            curr_run = 1
    return max_run / len(text)


def strip_scheme(raw_url: str) -> str:
    u = raw_url.strip()
    lower = u.lower()
    if lower.startswith('https://'):
        return u[8:]
    if lower.startswith('http://'):
        return u[7:]
    return u


def normalize_homoglyphs(text: str) -> tuple[str, int]:
    non_ascii_count = 0
    folded = []
    for ch in text:
        if ord(ch) > 127:
            non_ascii_count += 1
            folded.append(HOMOGLYPH_MAP.get(ch, '?'))
        else:
            folded.append(ch)
    return ''.join(folded), non_ascii_count


def extract_root_domain(raw_url: str) -> str:
    u = raw_url.strip()
    if '://' not in u:
        u = 'http://' + u
    try:
        host = urlparse(u).hostname or ''
    except Exception:
        host = ''
    host = host.lower().strip('.')
    if host.startswith('www.'):
        host = host[4:]
    return host or raw_url.lower()[:60]


def brand_typosquat_score(host: str) -> float:
    """Compute highest similarity to protected brand names excluding exact ASCII official match."""
    if not host:
        return 0.0
    raw_no_www = host.lower().strip('.')
    if raw_no_www.startswith('www.'):
        raw_no_www = raw_no_www[4:]

    folded_host, homo_cnt = normalize_homoglyphs(host.lower())
    parts = [p for p in re.split(r'[.\-_]', folded_host) if len(p) >= 3]
    parts = [p for p in parts if p not in ('www', 'com', 'org', 'net', 'edu', 'gov', 'info', 'co')]
    if not parts:
        return 0.0

    leet_map = str.maketrans({'0': 'o', '1': 'l', '3': 'e', '4': 'a', '5': 's', '7': 't', '@': 'a'})
    best_sim = 0.0
    host_no_www = folded_host[4:] if folded_host.startswith('www.') else folded_host
    base_label = host_no_www.split('.')[0] if '.' in host_no_www else host_no_www

    for brand in TARGET_BRANDS:
        if homo_cnt == 0 and (raw_no_www == f"{brand}.com" or raw_no_www.endswith(f".{brand}.com")):
            return 0.0
        if homo_cnt > 0 and brand in host_no_www:
            return 1.0
        for part in parts:
            norm_part = part.translate(leet_map)
            if brand in norm_part and part != brand:
                return 1.0
            if norm_part == brand and part != brand:
                return 0.98
            sim = SequenceMatcher(None, norm_part, brand).ratio()
            if sim > best_sim and sim >= 0.72 and part != brand:
                best_sim = sim
            if brand in base_label.translate(leet_map) and base_label != brand:
                best_sim = max(best_sim, 0.95)
    return float(best_sim)


# 24 Leakage-Free Host-Level Information-Theoretic, Structural, and Adversarial Features
FEATURE_NAMES = [
    'host_entropy',
    'sld_entropy',
    'kl_div_english',
    'vowel_consonant_entropy',
    'char_continuation_rate',
    'unique_char_ratio_host',
    'max_consonant_run',
    'host_len',
    'sld_len',
    'num_dots_host',
    'num_hyphens_host',
    'num_digits_host',
    'digit_ratio_host',
    'vowel_ratio_host',
    'num_subdomains',
    'tld_len',
    'is_abuse_tld',
    'is_free_hosting',
    'has_ip_host',
    'has_at_symbol',
    'punycode_flag',
    'homoglyph_count',
    'suspicious_token_host',
    'brand_typosquat_score',
]


def extract_url_features(raw_url: str) -> dict:
    """Extract 24 leakage-free, scheme- and path-invariant domain features from a raw URL."""
    raw = (raw_url or '').strip()
    no_scheme = strip_scheme(raw)
    _, url_homoglyphs = normalize_homoglyphs(no_scheme)

    parse_target = 'http://' + no_scheme if '://' not in raw else raw
    try:
        parsed = urlparse(parse_target)
        host_raw = (parsed.netloc or '').split('@')[-1].split(':')[0]
    except Exception:
        host_raw = no_scheme.split('/')[0]

    host_folded, host_homoglyphs = normalize_homoglyphs(host_raw.lower())
    homoglyph_total = max(url_homoglyphs, host_homoglyphs)

    host_no_www = host_folded[4:] if host_folded.startswith('www.') else host_folded
    host_len = max(1, len(host_no_www))

    host_parts = [p for p in host_no_www.split('.') if p]
    tld = host_parts[-1] if len(host_parts) >= 2 else ''
    sld = host_parts[-2] if len(host_parts) >= 2 else (host_parts[0] if host_parts else '')
    num_subdomains = max(0, len(host_parts) - 2)

    alpha_host = [c for c in host_no_www if 'a' <= c <= 'z']
    vowel_cnt = sum(1 for c in alpha_host if c in VOWELS)
    vowel_ratio = vowel_cnt / max(1, len(alpha_host))

    num_digits = sum(c.isdigit() for c in host_no_www)
    has_ip = 1 if IPV4_RE.match(host_folded) else 0
    has_at = 1 if '@' in no_scheme else 0
    punycode = 1 if 'xn--' in host_folded else 0
    is_free_host = 1 if any(host_folded == s or host_folded.endswith('.' + s) for s in FREE_HOST_SUFFIXES) else 0
    is_abuse_tld = 1 if tld in ABUSE_TLDS else 0

    suspicious_host = sum(1 for tok in SUSPICIOUS_TOKENS if tok in host_no_www)
    typosquat = brand_typosquat_score(host_raw)

    return {
        'host_entropy': shannon_entropy(host_no_www),
        'sld_entropy': shannon_entropy(sld),
        'kl_div_english': kl_divergence_english(host_no_www),
        'vowel_consonant_entropy': vowel_consonant_entropy(host_no_www),
        'char_continuation_rate': char_continuation_rate(host_no_www),
        'unique_char_ratio_host': len(set(host_no_www)) / host_len,
        'max_consonant_run': float(max_consonant_run(host_no_www)),
        'host_len': float(len(host_no_www)),
        'sld_len': float(len(sld)),
        'num_dots_host': float(host_folded.count('.')),
        'num_hyphens_host': float(host_no_www.count('-')),
        'num_digits_host': float(num_digits),
        'digit_ratio_host': float(num_digits / host_len),
        'vowel_ratio_host': float(vowel_ratio),
        'num_subdomains': float(num_subdomains),
        'tld_len': float(len(tld)),
        'is_abuse_tld': float(is_abuse_tld),
        'is_free_hosting': float(is_free_host),
        'has_ip_host': float(has_ip),
        'has_at_symbol': float(has_at),
        'punycode_flag': float(punycode),
        'homoglyph_count': float(homoglyph_total),
        'suspicious_token_host': float(suspicious_host),
        'brand_typosquat_score': float(typosquat),
    }


def apply_adversarial_guard(base_prob: float, feats: dict) -> float:
    """Hybrid probability guard combining ML risk score with deterministic homoglyph/typosquatting alerts."""
    prob = float(base_prob)
    if feats['homoglyph_count'] > 0 or feats['punycode_flag'] > 0:
        prob = max(prob, 0.96)
    if feats['brand_typosquat_score'] >= 0.85:
        prob = max(prob, float(feats['brand_typosquat_score']))
    if feats['has_ip_host'] > 0 or feats['has_at_symbol'] > 0:
        prob = max(prob, 0.90)
    return min(1.0, prob)
