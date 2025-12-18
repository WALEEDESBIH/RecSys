"""Recommendation engine for the Django app.

This version is rebuilt to match the user's dataset schema:
- samsung_mobile_new_data.csv (columns: name, ratings, price, imgURL, storage_ram, os_processor, camera, display, network, battery)

Key features:
- Cleans/parses the raw text fields into numeric features (RAM, storage, camera MP, battery mAh, screen size).
- Converts price to USD during cleaning (real numeric conversion, not just changing the symbol).
- Keeps the original raw price string for reference.
- Produces explainable scores + ranked recommendations.
- No external services required.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
# Prefer the user's dataset name; fall back to the old enriched dataset if present.
DATA_PATH_CANDIDATES = [
    BASE_DIR / "data" / "samsung_mobile_new_data.csv",
    BASE_DIR.parent.parent / "samsung_mobile_new_data.csv",
    BASE_DIR / "data" / "smartphones_enriched.csv",
    BASE_DIR.parent.parent / "smartphones_enriched.csv",
]

# Exchange rates are configurable via environment variables.
# If the dataset contains the Yen symbol (¥) it will use JPY_TO_USD_RATE.
# If it contains the Rupee symbol (₹) it will use INR_TO_USD_RATE.
JPY_TO_USD_RATE = float(os.getenv("JPY_TO_USD_RATE", "0.0065"))   # default placeholder
INR_TO_USD_RATE = float(os.getenv("INR_TO_USD_RATE", "0.0110"))   # default placeholder
FORCE_PRICE_CURRENCY = os.getenv("FORCE_PRICE_CURRENCY", "").strip().upper()  # "JPY" or "INR" or "USD"

_NUM_RE = re.compile(r"[-+]?\d[\d,]*\.?\d*")


def _to_float(x: Any) -> float:
    try:
        if x is None:
            return float("nan")
        if isinstance(x, (int, float, np.number)):
            return float(x)
        s = str(x)
        m = _NUM_RE.search(s)
        if not m:
            return float("nan")
        return float(m.group(0).replace(",", ""))
    except Exception:
        return float("nan")


def price_to_usd(raw: Any) -> float:
    """Convert a raw price string to USD numeric.

    Supports values like:
      - "¥12,800", "JPY 12800"
      - "₹9,499", "INR 9499"
      - "$199", "USD 199"
      - If unknown, defaults to INR (because many datasets use ₹).
    """
    if raw is None:
        return float("nan")
    s = str(raw).strip()
    amount = _to_float(s)
    if not np.isfinite(amount):
        return float("nan")

    cur = FORCE_PRICE_CURRENCY
    if not cur:
        up = s.upper()
        if "JPY" in up or "¥" in s:
            cur = "JPY"
        elif "INR" in up or "₹" in s:
            cur = "INR"
        elif "USD" in up or "$" in s:
            cur = "USD"
        else:
            cur = "INR"

    if cur == "USD":
        return amount
    if cur == "JPY":
        return amount * JPY_TO_USD_RATE
    if cur == "INR":
        return amount * INR_TO_USD_RATE
    return amount


def _minmax(series: pd.Series) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce")
    if len(s) == 0:
        return pd.Series(dtype=float)
    mn = np.nanmin(s)
    mx = np.nanmax(s)
    if not np.isfinite(mn) or not np.isfinite(mx) or mx == mn:
        return pd.Series(np.zeros(len(series)), index=series.index)
    return (s - mn) / (mx - mn)


def _extract_gb(text: Any, key: str) -> float:
    """Extract GB value for a given key from a merged spec string.

    Example storage_ram contains: "Internal Storage64 GBRAM4 GB..."
    """
    if text is None:
        return float("nan")
    s = str(text)
    pattern = rf"{re.escape(key)}\s*([0-9]+(?:\.[0-9]+)?)\s*GB"
    m = re.search(pattern, s, flags=re.I)
    if m:
        return float(m.group(1))
    return float("nan")


def _extract_battery_mah(text: Any) -> float:
    if text is None:
        return float("nan")
    s = str(text)
    m = re.search(r"Battery\s*Capacity\s*([0-9,]+)\s*mAh", s, flags=re.I)
    if m:
        return float(m.group(1).replace(",", ""))
    m = re.search(r"([0-9,]+)\s*mAh", s, flags=re.I)
    if m:
        return float(m.group(1).replace(",", ""))
    return float("nan")


def _extract_screen_inch(text: Any) -> float:
    if text is None:
        return float("nan")
    s = str(text)
    m = re.search(r"\((\d+(?:\.\d+)?)\s*inch\)", s, flags=re.I)
    if m:
        return float(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?)\s*inch", s, flags=re.I)
    if m:
        return float(m.group(1))
    return float("nan")


def _detect_display_type(text: Any) -> str:
    if text is None:
        return "Unknown"
    s = str(text).lower()
    if "super amoled" in s or "amoled" in s or "oled" in s:
        return "AMOLED"
    if "ips" in s or "lcd" in s or "pls" in s:
        return "LCD"
    return "Unknown"


def _extract_camera_mps(text: Any) -> Tuple[float, float]:
    """Return (rear_mp, front_mp) based on heuristics."""
    if text is None:
        return float("nan"), float("nan")
    s = str(text)

    rear = float("nan")
    front = float("nan")

    m = re.search(r"Primary\s*Camera\s*([^A-Z]*?)\b", s, flags=re.I)
    if m:
        chunk = m.group(1)
        nums = [float(x.replace(",", "")) for x in re.findall(r"(\d+(?:\.\d+)?)\s*MP", chunk, flags=re.I)]
        if nums:
            rear = nums[0]

    m = re.search(r"(Secondary\s*Camera|Front\s*Camera)\s*([^A-Z]*?)\b", s, flags=re.I)
    if m:
        chunk = m.group(2)
        nums = [float(x.replace(",", "")) for x in re.findall(r"(\d+(?:\.\d+)?)\s*MP", chunk, flags=re.I)]
        if nums:
            front = nums[0]

    if not np.isfinite(rear) or (not np.isfinite(front)):
        nums_all = [float(x.replace(",", "")) for x in re.findall(r"(\d+(?:\.\d+)?)\s*MP", s, flags=re.I)]
        if nums_all:
            if not np.isfinite(rear):
                rear = nums_all[0]
            if not np.isfinite(front) and len(nums_all) >= 2:
                front = nums_all[-1]

    return rear, front


def _detect_5g(text: Any) -> int:
    if text is None:
        return 0
    s = str(text).upper()
    return 1 if "5G" in s else 0
def _extract_chipset_name(text: Any) -> str:
    if text is None:
        return ""
    s = str(text)
    m = re.search(r"Processor\s*Type\s*([A-Za-z0-9\s\-\+]+?)\s*Processor\s*Core", s, flags=re.I)
    if m:
        return m.group(1).strip()
    # fallback: try common names
    m = re.search(r"(Snapdragon\s*\d+\w*|Exynos\s*\d+|Dimensity\s*\d+)", s, flags=re.I)
    return (m.group(1).strip() if m else "")

def _chipset_tier(chip_name: str, text: Any) -> float:
    name = (chip_name or "").upper()
    s = str(text or "").upper()

    # Snapdragon tiers
    if "SNAPDRAGON" in name:
        m = re.search(r"SNAPDRAGON\s*(\d+)", name)
        if m:
            n = int(m.group(1))
            if n >= 8:
                return 0.95
            if n >= 7:
                return 0.80
            if n >= 6:
                return 0.65
            return 0.50

    # Exynos tiers (rough)
    if "EXYNOS" in name:
        m = re.search(r"EXYNOS\s*(\d+)", name)
        if m:
            n = int(m.group(1))
            if n >= 2200:
                return 0.90
            if n >= 1280:
                return 0.75
            if n >= 980:
                return 0.70
            if n >= 850:
                return 0.55
            return 0.50

    # Dimensity tiers
    if "DIMENSITY" in name:
        m = re.search(r"DIMENSITY\s*(\d+)", name)
        if m:
            n = int(m.group(1))
            if n >= 9000:
                return 0.92
            if n >= 8000:
                return 0.82
            if n >= 7000:
                return 0.72
            return 0.60

    # fallback: use clock speed if exists
    m = re.search(r"Primary\s*Clock\s*Speed\s*([0-9.]+)\s*GHz", s, flags=re.I)
    if m:
        ghz = float(m.group(1))
        # map ~1.5..3.2 GHz -> 0.50..0.90
        return float(np.clip(0.35 + (ghz - 1.5) * 0.25, 0.45, 0.90))

    return 0.60  # neutral default

def _infer_year_from_android(text: Any) -> float:
    """Approximate release year from Android version (dataset lacks explicit year)."""
    if text is None:
        return float("nan")
    s = str(text)
    m = re.search(r"Android\s*(\d{1,2})", s, flags=re.I)
    if not m:
        return float("nan")
    v = int(m.group(1))
    # approx mapping (good for graduation projects)
    mapping = {15: 2024, 14: 2023, 13: 2022, 12: 2021, 11: 2020, 10: 2019, 9: 2018}
    return float(mapping.get(v, float("nan")))


def clean_dataset(raw: pd.DataFrame) -> pd.DataFrame:
    """Clean and normalize the dataset into a consistent schema."""
    df = raw.copy()

    if "name" in df.columns:
        df["model"] = df["name"].astype(str)
    else:
        df["model"] = df.index.astype(str)

    df["brand_name"] = "samsung"
# chipset + estimated year
    df["chipset_name"] = df["os_processor"].apply(_extract_chipset_name) if "os_processor" in df.columns else ""
    df["chipset_tier"] = df.apply(lambda r: _chipset_tier(r.get("chipset_name", ""), r.get("os_processor", "")), axis=1)
    df["release_year"] = df["os_processor"].apply(_infer_year_from_android) if "os_processor" in df.columns else np.nan

    if "price" not in df.columns:
        df["price"] = np.nan
    df["price_raw"] = df["price"].astype(str)
    df["price_usd"] = df["price"].apply(price_to_usd)

    if "storage_ram" not in df.columns:
        df["storage_ram"] = ""
    df["ram_capacity"] = df["storage_ram"].apply(lambda t: _extract_gb(t, "RAM"))
    df["internal_memory"] = df["storage_ram"].apply(lambda t: _extract_gb(t, "Internal Storage"))

    if "camera" not in df.columns:
        df["camera"] = ""
    cams = df["camera"].apply(_extract_camera_mps)
    df["primary_camera_rear"] = cams.apply(lambda x: x[0])
    df["primary_camera_front"] = cams.apply(lambda x: x[1])

    if "display" not in df.columns:
        df["display"] = ""
    df["screen_size"] = df["display"].apply(_extract_screen_inch)
    df["display_type"] = df["display"].apply(_detect_display_type)

    if "network" not in df.columns:
        df["network"] = ""
    df["5G_or_not"] = df["network"].apply(_detect_5g)

    if "battery" not in df.columns:
        df["battery"] = ""
    df["battery_capacity"] = df["battery"].apply(_extract_battery_mah)

    # Keep inferred/parsed columns if we already computed them above.
    df["fast_charging_available"] = df["fast_charging_available"] if "fast_charging_available" in df.columns else 0
    if "fast_charging" not in df.columns:
        df["fast_charging"] = np.nan
    if "release_year" not in df.columns:
        df["release_year"] = np.nan
    if "weight_g" not in df.columns:
        df["weight_g"] = np.nan

    if "ratings" in df.columns:
        df["ratings"] = pd.to_numeric(df["ratings"], errors="coerce")
    else:
        df["ratings"] = np.nan

    if "imgURL" not in df.columns:
        df["imgURL"] = ""

    return df


def compute_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Compute normalized scores (0..1) for ranking."""
    x = df.copy()

    ram_n = _minmax(pd.to_numeric(x.get("ram_capacity"), errors="coerce").fillna(0))
    rat_n = _minmax(pd.to_numeric(x.get("ratings"), errors="coerce").fillna(0))
    chip_n = pd.to_numeric(x.get("chipset_tier"), errors="coerce").fillna(0.60).clip(0, 1)
    x["score_perf"] = (ram_n * 0.45) + (rat_n * 0.20) + (chip_n * 0.35)


    x["score_camera"] = (
        _minmax(x.get("primary_camera_rear")) * 0.70 +
        _minmax(x.get("primary_camera_front")) * 0.30
    )

    x["score_battery"] = _minmax(x.get("battery_capacity"))

    type_map = {"AMOLED": 1.0, "LCD": 0.6, "Unknown": 0.5}
    x["score_display_type"] = (
        x.get("display_type", "Unknown").astype(str).map(type_map).fillna(0.5) * 0.65 +
        _minmax(x.get("screen_size")) * 0.35
    )

    year = pd.to_numeric(x.get("release_year"), errors="coerce")
    if year.notna().any():
        x["score_year"] = _minmax(year)
    else:
        x["score_year"] = 0.5

    weight = pd.to_numeric(x.get("weight_g"), errors="coerce")
    if weight.notna().any():
        ideal = 185.0
        dist = (weight - ideal).abs()
        x["score_weight"] = 1 - _minmax(dist)
    else:
        x["score_weight"] = 0.5

    return x


DEFAULT_WEIGHTS: Dict[str, float] = {
    "performance": 1,
    "camera": 1,
    "battery": 1,
    "display": 1,
    "year": 1,
    "weight": 1,
}


def normalize_weights(weights: Dict[str, float]) -> Dict[str, float]:
    w = {k: float(max(0, weights.get(k, 0))) for k in DEFAULT_WEIGHTS.keys()}
    total = sum(w.values())
    if total <= 0:
        w = {k: 1.0 for k in DEFAULT_WEIGHTS}
        total = float(len(w))
    return {k: v / total for k, v in w.items()}


@dataclass
class Preferences:
    max_year: Optional[float] = None
    min_chip_tier: Optional[float] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    brands: Optional[List[str]] = None
    require_5g: bool = False
    min_ram: Optional[float] = None
    min_storage: Optional[float] = None
    min_year: Optional[float] = None
    max_weight: Optional[float] = None
    min_screen: Optional[float] = None
    max_screen: Optional[float] = None
    require_fast_charge: bool = False
    top_n: int = 10
    weights: Optional[Dict[str, float]] = None


def apply_hard_filters(df: pd.DataFrame, prefs: Preferences) -> pd.DataFrame:
    x = df.copy()

    if prefs.min_price is not None:
        x = x[pd.to_numeric(x['price_usd'], errors='coerce') >= float(prefs.min_price)]
    if prefs.max_price is not None:
        x = x[pd.to_numeric(x['price_usd'], errors='coerce') <= float(prefs.max_price)]

    if prefs.min_ram is not None and 'ram_capacity' in x.columns:
        x = x[pd.to_numeric(x['ram_capacity'], errors='coerce') >= float(prefs.min_ram)]
    if prefs.min_storage is not None and 'internal_memory' in x.columns:
        x = x[pd.to_numeric(x['internal_memory'], errors='coerce') >= float(prefs.min_storage)]

    if prefs.require_5g and '5G_or_not' in x.columns:
        x = x[pd.to_numeric(x['5G_or_not'], errors='coerce').fillna(0).astype(int) == 1]

    if prefs.brands:
        # normalize brands to lowercase for matching
        bset = {str(b).strip().lower() for b in prefs.brands if str(b).strip()}
        if bset and 'brand_name' in x.columns:
            x = x[x['brand_name'].astype(str).str.lower().isin(bset)]

    if prefs.min_year is not None and 'release_year' in x.columns:
        yr = pd.to_numeric(x['release_year'], errors='coerce')
        if yr.notna().any():
            x = x[yr >= float(prefs.min_year)]
    if prefs.max_year is not None and 'release_year' in x.columns:
        yr = pd.to_numeric(x['release_year'], errors='coerce')
        if yr.notna().any():
            x = x[yr <= float(prefs.max_year)]

    if prefs.min_chip_tier is not None and 'chipset_tier' in x.columns:
        ct = pd.to_numeric(x['chipset_tier'], errors='coerce').fillna(0.60)
        x = x[ct >= float(prefs.min_chip_tier)]

    if prefs.max_weight is not None and 'weight_g' in x.columns:
        wg = pd.to_numeric(x['weight_g'], errors='coerce')
        if wg.notna().any():
            x = x[wg <= float(prefs.max_weight)]

    if prefs.min_screen is not None and 'screen_size' in x.columns:
        sc = pd.to_numeric(x['screen_size'], errors='coerce')
        if sc.notna().any():
            x = x[sc >= float(prefs.min_screen)]
    if prefs.max_screen is not None and 'screen_size' in x.columns:
        sc = pd.to_numeric(x['screen_size'], errors='coerce')
        if sc.notna().any():
            x = x[sc <= float(prefs.max_screen)]

    return x

def score_and_rank(df: pd.DataFrame, weights: Dict[str, float], top_n: int) -> pd.DataFrame:
    w = normalize_weights(weights)
    x = df.copy()

    x["final_score"] = (
        w["performance"] * x["score_perf"] +
        w["camera"] * x["score_camera"] +
        w["battery"] * x["score_battery"] +
        w["display"] * x["score_display_type"] +
        w["year"] * x["score_year"] +
        w["weight"] * x["score_weight"]
    )
    x["final_score_pct"] = (x["final_score"] * 100.0).round(2)
    return x.sort_values("final_score", ascending=False).head(int(top_n))


def explain_row(row: pd.Series) -> Dict[str, Any]:
    def pct(v: Any) -> int:
        try:
            return int(round(float(v) * 100))
        except Exception:
            return 0

    breakdown = {
        "performance": pct(row.get("score_perf", 0)),
        "camera": pct(row.get("score_camera", 0)),
        "battery": pct(row.get("score_battery", 0)),
        "display": pct(row.get("score_display_type", 0)),
        "year": pct(row.get("score_year", 0)),
        "weight": pct(row.get("score_weight", 0)),
    }

    pros: List[str] = []
    cons: List[str] = []

    if row.get("score_perf", 0) >= 0.70:
        pros.append("Strong performance")
    elif row.get("score_perf", 0) <= 0.35:
        cons.append("Average performance")

    if row.get("score_camera", 0) >= 0.70:
        pros.append("Great camera")
    elif row.get("score_camera", 0) <= 0.35:
        cons.append("Average camera")

    if row.get("score_battery", 0) >= 0.70:
        pros.append("Long battery life")
    elif row.get("score_battery", 0) <= 0.35:
        cons.append("Average battery")

    if row.get("score_display_type", 0) >= 0.70:
        pros.append("Great display")
    elif row.get("score_display_type", 0) <= 0.45:
        cons.append("Average display")

    if int(row.get("5G_or_not", 0) or 0) == 1:
        pros.append("Supports 5G")

    if not pros:
        pros.append("Balanced specs for the price")

    return {"pros": pros, "cons": cons, "breakdown": breakdown}


class RecommenderService:
    def __init__(self) -> None:
        self._df: Optional[pd.DataFrame] = None
        self._path_used: Optional[Path] = None

    @property
    def df(self) -> pd.DataFrame:
        if self._df is None:
            path = None
            for p in DATA_PATH_CANDIDATES:
                if p.exists():
                    path = p
                    break
            if path is None:
                raise FileNotFoundError(
                    "No dataset found. Put your CSV in recommender_app/data/ "
                    "as samsung_mobile_new_data.csv (preferred) or smartphones_enriched.csv."
                )
            self._path_used = path
            raw = pd.read_csv(path)
            cleaned = clean_dataset(raw)
            scored = compute_scores(cleaned)
            self._df = scored
        return self._df

    def recommend(self, prefs: Preferences) -> Tuple[pd.DataFrame, str]:
        weights = prefs.weights or DEFAULT_WEIGHTS
        filtered = apply_hard_filters(self.df, prefs)
        if filtered.empty:
            return filtered, "No results match your current constraints."
        ranked = score_and_rank(filtered, weights=weights, top_n=prefs.top_n)
        return ranked, ""


SERVICE = RecommenderService()