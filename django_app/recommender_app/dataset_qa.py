from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

import pandas as pd

_AR_RE = re.compile(r"[\u0600-\u06FF]")

def detect_lang(text: str) -> str:
    return "ar" if _AR_RE.search(text or "") else "en"

def _norm(text: str) -> str:
    text = (text or "").lower()
    # keep letters/numbers/space only
    text = re.sub(r"[^a-z0-9\u0600-\u06ff\s]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

def _tokens(text: str) -> set[str]:
    return set(_norm(text).split())

@dataclass(frozen=True)
class Match:
    idx: int
    name: str
    score: float

class DatasetQA:
    """
    Ultra-fast Q&A over the already-loaded SERVICE.df DataFrame.
    - Works without any LLM (always < ~50ms once DF is in memory)
    - Answers per-phone spec questions: price, battery, camera, RAM, storage, display, 5G, year, weight, ratings, etc.
    """

    def __init__(self, df: pd.DataFrame) -> None:
        self.df = df
        # Precompute searchable names
        names = []
        for i, row in df.iterrows():
            name = str(row.get("name") or row.get("model") or "").strip()
            brand = str(row.get("brand_name") or "").strip()
            model = str(row.get("model") or "").strip()
            full = (brand + " " + model).strip()
            if full and full.lower() != name.lower():
                names.append((i, full))
            if name:
                names.append((i, name))
            if model:
                names.append((i, model))
        # unique by normalized string, keep first
        seen = set()
        self._candidates: list[tuple[int,str,str,set[str]]] = []
        for i, n in names:
            nn = _norm(n)
            if not nn or nn in seen:
                continue
            seen.add(nn)
            self._candidates.append((i, n, nn, _tokens(n)))

    def match_phone(self, message: str) -> Optional[Match]:
        msgn = _norm(message)
        if not msgn:
            return None

        # 1) substring match -> prefer longest
        best = None
        for i, orig, nn, _toks in self._candidates:
            if nn and nn in msgn:
                if best is None or len(nn) > len(best[2]):
                    best = (i, orig, nn, 10.0 + len(nn) / 100.0)
        if best:
            return Match(idx=best[0], name=best[1], score=best[3])

        # 2) token overlap (cheap fuzzy)
        mtoks = _tokens(message)
        if len(mtoks) < 2:
            return None

        best_i = None
        best_score = 0.0
        best_name = ""
        for i, orig, _nn, toks in self._candidates:
            inter = mtoks & toks
            if len(inter) >= 2:
                s = len(inter) / max(1, len(toks))
                if s > best_score:
                    best_score = s
                    best_i = i
                    best_name = orig
        if best_i is None or best_score < 0.20:
            return None
        return Match(idx=best_i, name=best_name, score=best_score)

    def answer(self, message: str) -> str:
        lang = detect_lang(message)

        m = self.match_phone(message)
        if not m:
            return ""

        row = self.df.loc[m.idx]

        # intent keywords (ar + en)
        msg = message.lower()
        wants_all = bool(re.search(r"\bspecs\b|\bspecification\b|\bالمواصفات\b|\bتفاصيل\b|\binfo\b", msg))
        wants_price = bool(re.search(r"\bprice\b|\bcost\b|\b\$\b|\bسعر\b|\bثمن\b", msg))
        wants_rating = bool(re.search(r"\brating\b|\bratings\b|\bstars\b|\bتقييم\b|\bنجوم\b", msg))
        wants_ram = bool(re.search(r"\bram\b|\bmemory\b|\bرام\b", msg))
        wants_storage = bool(re.search(r"\bstorage\b|\brom\b|\binternal\b|\bتخزين\b|\bمساحة\b", msg))
        wants_camera = bool(re.search(r"\bcamera\b|\bكاميرا\b|\bتصوير\b|\bميجا\b", msg))
        wants_battery = bool(re.search(r"\bbattery\b|\bmah\b|\bبطارية\b", msg))
        wants_screen = bool(re.search(r"\bscreen\b|\bdisplay\b|\bشاشة\b|\bحجم\b", msg))
        wants_5g = bool(re.search(r"\b5g\b|\bnetwork\b|\bالجيل\s*الخامس\b|\bشبكة\b", msg))
        wants_year = bool(re.search(r"\byear\b|\brelease\b|\bسنة\b|\bاصدار\b|\bإصدار\b", msg))
        wants_weight = bool(re.search(r"\bweight\b|\bوزن\b|\bgram\b|\bg\b", msg))
        wants_fast = bool(re.search(r"fast\s*charge|charging|شحن\s*سريع|شحن", msg))

        # If user asked general "specs" or multiple intents -> show summary
        asked_any = any([wants_price,wants_rating,wants_ram,wants_storage,wants_camera,wants_battery,wants_screen,wants_5g,wants_year,wants_weight,wants_fast])
        multi = sum(int(x) for x in [wants_price,wants_rating,wants_ram,wants_storage,wants_camera,wants_battery,wants_screen,wants_5g,wants_year,wants_weight,wants_fast]) >= 2
        if wants_all or multi or (asked_any and not any([wants_price,wants_rating,wants_ram,wants_storage,wants_camera,wants_battery,wants_screen,wants_5g,wants_year,wants_weight,wants_fast]) ):
            # unreachable; kept for safety
            pass

        # Build quick values
        def g(key: str, default: str = "") -> Any:
            v = row.get(key, default)
            return v if v is not None else default

        name = str(g("name") or g("model") or m.name)
        brand = str(g("brand_name") or "").strip()
        if brand and brand.lower() not in name.lower():
            title = f"{brand} {name}"
        else:
            title = name

        price_usd = g("price_usd", None)
        price_raw = g("price_raw", "") or g("price", "")
        try:
            price_str = f"${float(price_usd):,.0f}" if price_usd is not None and str(price_usd) != "" else str(price_raw)
        except Exception:
            price_str = str(price_raw)

        rating = g("ratings", "")
        ram = g("ram_capacity", "")
        storage = g("internal_memory", "")
        cam_r = g("primary_camera_rear", "")
        cam_f = g("primary_camera_front", "")
        battery = g("battery_capacity", "")
        screen = g("screen_size", "")
        dtype = g("display_type", "")
        is5g = g("5G_or_not", 0)
        year = g("release_year", "")
        weight = g("weight_g", "")
        fast = g("fast_charging", "") or g("fast_charging_available","")

        def yn(v: Any) -> str:
            try:
                return "Yes" if int(v) == 1 else "No"
            except Exception:
                return "Yes" if str(v).strip().lower() in {"yes","true","1"} else "No"

        if wants_all or multi or (not asked_any):
            # Full compact summary card
            if lang == "ar":
                return (
                    f"{title}\n"
                    f"- السعر: {price_str}\n"
                    f"- التقييم: {rating}\n"
                    f"- RAM: {ram} GB\n"
                    f"- التخزين: {storage} GB\n"
                    f"- الكاميرا (خلفي/أمامي): {cam_r} / {cam_f} MP\n"
                    f"- البطارية: {battery} mAh\n"
                    f"- الشاشة: {screen} ({dtype})\n"
                    f"- 5G: {yn(is5g)}\n"
                    f"- سنة الإصدار: {year}\n"
                    f"- الوزن: {weight} g\n"
                ).strip()
            else:
                return (
                    f"{title}\n"
                    f"- Price: {price_str}\n"
                    f"- Rating: {rating}\n"
                    f"- RAM: {ram} GB\n"
                    f"- Storage: {storage} GB\n"
                    f"- Cameras (rear/front): {cam_r} / {cam_f} MP\n"
                    f"- Battery: {battery} mAh\n"
                    f"- Screen: {screen} ({dtype})\n"
                    f"- 5G: {yn(is5g)}\n"
                    f"- Release year: {year}\n"
                    f"- Weight: {weight} g\n"
                ).strip()

        # Single-attribute answers
        if wants_price:
            return (f"سعر {title} هو {price_str}." if lang == "ar" else f"{title} price is {price_str}.")
        if wants_rating:
            return (f"تقييم {title}: {rating}." if lang == "ar" else f"{title} rating: {rating}.")
        if wants_ram:
            return (f"RAM في {title}: {ram} GB." if lang == "ar" else f"{title} RAM: {ram} GB.")
        if wants_storage:
            return (f"تخزين {title}: {storage} GB." if lang == "ar" else f"{title} storage: {storage} GB.")
        if wants_camera:
            return (f"كاميرا {title} (خلفي/أمامي): {cam_r} / {cam_f} MP." if lang == "ar" else f"{title} cameras (rear/front): {cam_r} / {cam_f} MP.")
        if wants_battery:
            return (f"بطارية {title}: {battery} mAh." if lang == "ar" else f"{title} battery: {battery} mAh.")
        if wants_screen:
            if lang == "ar":
                return f"شاشة {title}: {screen} ({dtype})."
            return f"{title} screen: {screen} ({dtype})."
        if wants_5g:
            return (f"{title} يدعم 5G: {yn(is5g)}." if lang == "ar" else f"{title} supports 5G: {yn(is5g)}.")
        if wants_year:
            return (f"سنة إصدار {title}: {year}." if lang == "ar" else f"{title} release year: {year}.")
        if wants_weight:
            return (f"وزن {title}: {weight} g." if lang == "ar" else f"{title} weight: {weight} g.")
        if wants_fast:
            if lang == "ar":
                return f"الشحن السريع في {title}: {fast}."
            return f"{title} fast charging: {fast}."

        # fallback to summary
        return self.answer(message + " specs")

