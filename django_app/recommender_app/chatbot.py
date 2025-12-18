from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Tuple, Optional

from .kb import match_faq

_AR_RE = re.compile(r"[\u0600-\u06FF]")

def _is_ar(text: str) -> bool:
    return bool(_AR_RE.search(text or ""))

def _to_float(x: Any) -> Optional[float]:
    try:
        if x is None:
            return None
        if isinstance(x, (int, float)):
            return float(x)
        s = str(x).strip().replace(",", "")
        if not s:
            return None
        return float(s)
    except Exception:
        return None

def _extract_budget(msg: str) -> Tuple[Optional[float], Optional[float]]:
    """Supports:
      - 200 to 600 / 200-600
      - Arabic: من 200 الى 600 / من 200 إلى 600
    """
    if not msg:
        return None, None
    t = msg.strip()

    # Arabic range
    m_ar = re.search(r"من\s*(\d+(?:\.\d+)?)\s*(?:الى|إلى)\s*(\d+(?:\.\d+)?)", t)
    if m_ar:
        a = _to_float(m_ar.group(1))
        b = _to_float(m_ar.group(2))
        return a, b

    # English range
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:to|\-|\—)\s*(\d+(?:\.\d+)?)", t.lower())
    if m:
        a = _to_float(m.group(1))
        b = _to_float(m.group(2))
        return a, b

    return None, None

def _extract_ram(msg: str) -> Optional[float]:
    t = (msg or "").lower()
    m = re.search(r"\bram\s*(\d+)\b", t) or re.search(r"\b(\d+)\s*gb\s*ram\b", t)
    if m:
        return _to_float(m.group(1))
    m_ar = re.search(r"رام\s*(\d+)", msg or "")
    if m_ar:
        return _to_float(m_ar.group(1))
    return None

def _extract_storage(msg: str) -> Optional[float]:
    t = (msg or "").lower()
    m = re.search(r"\b(storage|rom)\s*(\d+)\b", t) or re.search(r"\b(\d+)\s*gb\s*(storage|rom)\b", t)
    if m:
        # pick the numeric group
        for g in m.groups():
            if g and str(g).isdigit():
                return _to_float(g)
    m_ar = re.search(r"(?:مساحة|تخزين)\s*(\d+)", msg or "")
    if m_ar:
        return _to_float(m_ar.group(1))
    return None

def _extract_5g(msg: str) -> bool:
    t = (msg or "").lower()
    return bool(re.search(r"\b5g\b", t) or "٥g" in msg or "٥جي" in msg)

def _detect_brands(msg: str, known_brands: List[str]) -> List[str]:
    low = (msg or "").lower()
    found = []
    for b in known_brands or []:
        if not b:
            continue
        if b.lower() in low:
            found.append(b)
    # de-dup preserve order
    out = []
    seen = set()
    for b in found:
        if b not in seen:
            out.append(b)
            seen.add(b)
    return out

def update_prefs_from_message(
    prefs_dict: Dict[str, Any],
    message: Any,
    known_brands: List[str],
) -> Tuple[Dict[str, Any], str, str]:
    """
    Fast rule-based preference update.
    Returns: (prefs, reply, lang)
    """
    if not isinstance(message, str):
        try:
            message = json.dumps(message, ensure_ascii=False)
        except Exception:
            message = str(message)

    msg = (message or "").strip()
    lang = "ar" if _is_ar(msg) else "en"

    prefs = dict(prefs_dict or {})
    prefs.setdefault("min_price", None)
    prefs.setdefault("max_price", None)
    prefs.setdefault("brands", [])
    prefs.setdefault("require_5g", False)
    prefs.setdefault("min_ram", None)
    prefs.setdefault("min_storage", None)
    prefs.setdefault("top_n", 10)
    prefs.setdefault("weights", {"performance": 1, "camera": 1, "battery": 1, "display": 1, "year": 1, "weight": 1})

    reply_parts: List[str] = []
    updated = False

    # Budget
    a, b = _extract_budget(msg)
    if a is not None and b is not None:
        mn, mx = (a, b) if a <= b else (b, a)
        prefs["min_price"] = float(mn)
        prefs["max_price"] = float(mx)
        updated = True
        reply_parts.append(f"✅ الميزانية: من {int(mn)} إلى {int(mx)}" if lang == "ar" else f"✅ Budget: {int(mn)} to {int(mx)}")

    # 5G
    if _extract_5g(msg):
        prefs["require_5g"] = True
        updated = True
        reply_parts.append("✅ 5G: نعم" if lang == "ar" else "✅ 5G: Yes")

    # RAM
    r = _extract_ram(msg)
    if r is not None and r > 0:
        prefs["min_ram"] = float(r)
        updated = True
        reply_parts.append(f"✅ RAM: {int(r)}GB")

    # Storage
    st = _extract_storage(msg)
    if st is not None and st > 0:
        prefs["min_storage"] = float(st)
        updated = True
        reply_parts.append(f"✅ Storage: {int(st)}GB")

    # Brands
    brands = _detect_brands(msg, known_brands)
    if brands:
        prefs["brands"] = brands
        updated = True
        reply_parts.append(("✅ الماركات: " if lang == "ar" else "✅ Brands: ") + ", ".join(brands))

    # If no prefs updated, try KB/FAQ quick answer (no LLaMA)
    if not updated:
        faq = match_faq(msg)
        if faq:
            return prefs, faq, lang

        if lang == "ar":
            return prefs, "اكتب تفضيلاتك مثل: من 200 إلى 600، 5G، RAM 8، Storage 128.", lang
        return prefs, "Type preferences like: 200 to 600, 5G, ram 8, storage 128.", lang

    reply = "\n".join(reply_parts) + ("\n✅ جارٍ جلب التوصيات..." if lang == "ar" else "\n✅ Fetching recommendations...")
    return prefs, reply, lang
