from __future__ import annotations

import json
from hashlib import sha1
import re
from pathlib import Path
from typing import Any, Dict, List

from django.http import JsonResponse, HttpRequest, HttpResponse
from django.conf import settings
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from .engine import SERVICE, Preferences, DEFAULT_WEIGHTS, explain_row
from .chatbot import update_prefs_from_message
from .kb_rag import build_kb_context, best_kb_fallback_answer
from .llama_client import is_llama_enabled, llama_extract_preferences, llama_answer_from_kb
from .dataset_qa import DatasetQA




_DATASET_QA: DatasetQA | None = None

def _get_dataset_qa() -> DatasetQA:
    global _DATASET_QA
    if _DATASET_QA is None:
        _DATASET_QA = DatasetQA(SERVICE.df)
    return _DATASET_QA
def _sanitize_json(obj: Any) -> Any:
    """Make an object JSON-safe for JavaScript JSON.parse().
    - Replaces NaN/Infinity with None
    - Converts numpy scalars to Python scalars
    - Recursively sanitizes lists/dicts
    """
    try:
        import math
    except Exception:
        math = None

    # numpy scalars
    try:
        import numpy as np
    except Exception:
        np = None

    if obj is None:
        return None
    if isinstance(obj, (str, bool, int)):
        return obj
    if isinstance(obj, float):
        if math and (math.isnan(obj) or math.isinf(obj)):
            return None
        return obj
    if np is not None and isinstance(obj, (np.integer, np.floating, np.bool_)):
        v = obj.item()
        return _sanitize_json(v)
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    # fallback: try best-effort cast
    try:
        return str(obj)
    except Exception:
        return None


def _json_response(data: Dict[str, Any], status: int = 200) -> JsonResponse:
    """Always return parseable JSON (no NaN/Infinity)."""
    safe_payload = _sanitize_json(data)
    return JsonResponse(
        safe_payload,
        status=status,
        json_dumps_params={"ensure_ascii": True, "allow_nan": False},
    )


def _known_brands() -> List[str]:
    df = SERVICE.df
    if "brand_name" not in df.columns:
        return []
    brands = sorted({str(b).strip() for b in df["brand_name"].dropna().unique() if str(b).strip()})
    return brands


def _safe_float(v: Any) -> float | None:
    try:
        if v is None:
            return None
        return float(v)
    except Exception:
        return None


def _price_display_usd(v: Any) -> str:
    try:
        x = float(v)
        if x != x:  # NaN
            return ""
        return f"${x:,.2f}"
    except Exception:
        return ""




_PREF_HINT_RE = re.compile(
    r"(\b\d+\s*(to|\-|\—)\s*\d+\b|\bbudget\b|\bprice\b|\bmin\b|\bmax\b|\b5g\b|\bram\b|\bstorage\b|\brecommend\b|\bsuggest\b|"
    r"ميزانية|السعر|من\s*\d+\s*(الى|إلى)\s*\d+|رشح|اقترح|تلفون|موبايل|ram|storage|5g)",
    re.IGNORECASE,
)

def _seems_preference_message(msg: str) -> bool:
    return bool(_PREF_HINT_RE.search(msg or ""))
def _prefs_from_session(request: HttpRequest) -> Dict[str, Any]:
    return request.session.get("prefs", {})


def _save_prefs_dict(request: HttpRequest, prefs: Dict[str, Any]) -> None:
    request.session["prefs"] = prefs
    request.session.modified = True


def _prefs_from_post(post) -> Preferences:
    def f(name: str) -> float | None:
        v = post.get(name)
        if v is None or str(v).strip() == "":
            return None
        try:
            return float(v)
        except Exception:
            return None

    brands = post.getlist("brands") if hasattr(post, "getlist") else None
    if brands:
        brands = [b for b in brands if str(b).strip()]
    else:
        brands = None

    top_n = post.get("top_n")
    try:
        top_n = int(top_n) if top_n else 10
    except Exception:
        top_n = 10
    top_n = max(1, min(50, top_n))

    weights = {
        "performance": float(post.get("w_performance") or 1),
        "camera": float(post.get("w_camera") or 1),
        "battery": float(post.get("w_battery") or 1),
        "display": float(post.get("w_display") or 1),
        "year": float(post.get("w_year") or 1),
        "weight": float(post.get("w_weight") or 1),
    }

    return Preferences(
        min_price=f("min_price"),
        max_price=f("max_price"),
        brands=brands,
        require_5g=bool(post.get("require_5g")),
        min_ram=f("min_ram"),
        min_storage=f("min_storage"),
        min_year=f("min_year"),
        max_year=f("max_year"),                 # ✅ NEW
        min_chip_tier=f("min_chip_tier"),       # ✅ NEW
        max_weight=f("max_weight"),
        min_screen=f("min_screen"),
        max_screen=f("max_screen"),
        require_fast_charge=bool(post.get("require_fast_charge")),
        top_n=top_n,
        weights=weights,
    )



def _local_image_url(remote_url: str) -> str:
    """If remote images are blocked (hotlink/CSP), serve a cached local copy when available.
    cache_images management command saves images under static/img/phones/<sha>.jpg
    """
    if not remote_url:
        return ""
    try:
        h = sha1(remote_url.encode("utf-8")).hexdigest()[:16] + ".jpg"
        rel = f"img/phones/{h}"
        for sdir in getattr(settings, "STATICFILES_DIRS", []):
            p = Path(sdir) / rel
            if p.exists():
                return settings.STATIC_URL.rstrip("/") + "/" + rel
    except Exception:
        return ""
    return ""


def _row_to_result(row) -> Dict[str, Any]:
    exp = explain_row(row)
    price_usd = row.get("price_usd")
    remote_img = row.get("imgURL") or row.get("img_url") or row.get("image_url") or ""
    img_url = _local_image_url(remote_img) or remote_img
    return {
        "brand_name": row.get("brand_name"),
        "model": row.get("model"),
        "price_usd": _safe_float(price_usd),
        "price_display": _price_display_usd(price_usd),
        "price_raw": row.get("price_raw") or row.get("price"),
        "final_score_pct": _safe_float(row.get("final_score_pct")),
        "ram_capacity": _safe_float(row.get("ram_capacity")),
        "internal_memory": _safe_float(row.get("internal_memory")),
        "screen_size": _safe_float(row.get("screen_size")),
        "display_type": row.get("display_type"),
        "battery_capacity": _safe_float(row.get("battery_capacity")),
        "release_year": _safe_float(row.get("release_year")),
        "weight_g": _safe_float(row.get("weight_g")),
        "is_5g": bool(int(row.get("5G_or_not", 0) or 0) == 1),
        "img_url": img_url,
        "pros": exp["pros"],
        "cons": exp["cons"],
        "breakdown": exp["breakdown"],
    }


@ensure_csrf_cookie
@require_http_methods(["GET"])
def home(request: HttpRequest) -> HttpResponse:
    prefs_dict = _prefs_from_session(request)

    ctx = {
        "prefs": {
            **{
                "min_price": None,
                "max_price": None,
                "brands": [],
                "require_5g": False,
                "min_ram": None,
                "min_storage": None,
                "min_year": None,
                "max_year": None,                 # ✅ NEW
                "min_chip_tier": None,            # ✅ NEW
                "max_weight": None,
                "min_screen": None,
                "max_screen": None,
                "require_fast_charge": False,
                "top_n": 10,
                "weights": DEFAULT_WEIGHTS,
            },
            **(prefs_dict or {}),
        },
        "brands": _known_brands(),
        "results": [],
        "error": "",
    }
    return render(request, "home.html", ctx)


@csrf_exempt
@require_http_methods(["POST"])
def recommend_ui(request: HttpRequest) -> HttpResponse:
    prefs_obj = _prefs_from_post(request.POST)

    prefs_dict = {
        "min_price": prefs_obj.min_price,
        "max_price": prefs_obj.max_price,
        "brands": prefs_obj.brands or [],
        "require_5g": bool(prefs_obj.require_5g),
        "min_ram": prefs_obj.min_ram,
        "min_storage": prefs_obj.min_storage,
        "min_year": prefs_obj.min_year,
        "max_year": getattr(prefs_obj, "max_year", None),
        "min_chip_tier": getattr(prefs_obj, "min_chip_tier", None),
        "max_weight": prefs_obj.max_weight,
        "min_screen": prefs_obj.min_screen,
        "max_screen": prefs_obj.max_screen,
        "require_fast_charge": bool(prefs_obj.require_fast_charge),
        "top_n": int(prefs_obj.top_n or 10),
        "weights": prefs_obj.weights or DEFAULT_WEIGHTS,
    }
    _save_prefs_dict(request, prefs_dict)

    df, err = SERVICE.recommend(prefs_obj)
    results = []
    if not df.empty:
        for _, row in df.iterrows():
            results.append(_row_to_result(row))

    ctx = {"prefs": prefs_dict, "brands": _known_brands(), "results": results, "error": err}
    return render(request, "home.html", ctx)


@csrf_exempt
@require_http_methods(["POST"])
def reset_api(request: HttpRequest) -> JsonResponse:
    """Clear session prefs (used by chatbot + recommendations)."""
    try:
        if "prefs" in request.session:
            del request.session["prefs"]
        request.session.modified = True
    except Exception:
        pass
    return _json_response({"ok": True})


@csrf_exempt
@require_http_methods(["POST"])
def recommend_api(request: HttpRequest) -> JsonResponse:
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except Exception:
        return _json_response({"error": "Invalid JSON", "results": []}, status=200)

    prefs = Preferences(
        min_price=payload.get("min_price"),
        max_price=payload.get("max_price"),
        brands=payload.get("brands"),
        require_5g=bool(payload.get("require_5g")),
        min_ram=payload.get("min_ram"),
        min_storage=payload.get("min_storage"),
        min_year=payload.get("min_year"),
        max_year=payload.get("max_year"),                 # ✅ NEW
        min_chip_tier=payload.get("min_chip_tier"),       # ✅ NEW
        max_weight=payload.get("max_weight"),
        min_screen=payload.get("min_screen"),
        max_screen=payload.get("max_screen"),
        require_fast_charge=bool(payload.get("require_fast_charge")),
        top_n=int(payload.get("top_n") or 10),
        weights=payload.get("weights") or DEFAULT_WEIGHTS,
    )

    try:
        df, err = SERVICE.recommend(prefs)
        results = []
        if not df.empty:
            for _, row in df.iterrows():
                results.append(_row_to_result(row))
        return _json_response({"error": err, "results": results}, status=200)
    except Exception as e:
        return _json_response({"error": f"Server error: {e}", "results": []}, status=200)


@csrf_exempt
@require_http_methods(["POST"])
@csrf_exempt
@require_http_methods(["POST"])
def chat_api(request: HttpRequest) -> JsonResponse:
    """Chat endpoint used by static/js/chat.js.

    Behavior:
    - Preference messages (budget/5g/ram/storage/brand...) -> fast local parsing + recommendations
    - Questions (how/what/why/شرح/مساعدة/?) -> KB retrieval from kb.py + LLaMA answer (if enabled)
    """
    # Always return JSON (even on server error) so the frontend doesn't break.
    try:
        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            payload = {}

        message = payload.get("message", "")
        if not isinstance(message, str):
            message = str(message)

        message = message.strip()
        prefs_dict = _prefs_from_session(request)

        # If user asks a question (not a preference update):
        if message and (not _seems_preference_message(message)):
            lang = "ar" if any("\u0600" <= ch <= "\u06FF" for ch in message) else "en"

            # 1) FAST: answer directly from the dataset (no LLM). This should be < ~50ms once DF is loaded.
            try:
                ds_answer = _get_dataset_qa().answer(message).strip()
            except Exception:
                ds_answer = ""
            if ds_answer:
                return _json_response(
                    {"reply": ds_answer, "prefs": prefs_dict, "results": [], "lang": lang, "error": ""},
                    status=200,
                )

            # 2) KB (fast retrieval) fallback
            kb_context, _hits = build_kb_context(message, lang=lang, k=4)
            kb_fallback = best_kb_fallback_answer(message, lang=lang)

            # 3) Optional: LLaMA (Ollama) with a *hard* timeout so responses stay fast.
            if is_llama_enabled() and kb_context:
                try:
                    answer = llama_answer_from_kb(message, kb_context, lang=lang, timeout=1.2).strip()
                except Exception:
                    answer = ""
                dont_know = "لا أملك هذه المعلومة في قاعدة البيانات." if lang == "ar" else "I don't have that information in my dataset."
                if answer and answer != dont_know:
                    return _json_response(
                        {"reply": answer, "prefs": prefs_dict, "results": [], "lang": lang, "error": ""},
                        status=200,
                    )

            # If no LLM answer (or disabled), return KB fallback (always instant)
            return _json_response(
                {"reply": kb_fallback, "prefs": prefs_dict, "results": [], "lang": lang, "error": ""},
                status=200,
            )

        # Otherwise: preferences flow (FAST) -> update prefs -> recommend

        # Otherwise: preferences flow (FAST) -> update prefs -> recommend
        prefs, reply, lang = update_prefs_from_message(prefs_dict, message, _known_brands())

        # Save prefs
        _save_prefs_dict(request, prefs)

        # Run recommendation
        try:
            weights = prefs.get("weights") or DEFAULT_WEIGHTS
            prefs_obj = Preferences(
                max_year=_safe_float(prefs.get("max_year")),
                min_chip_tier=_safe_float(prefs.get("min_chip_tier")),
                min_price=_safe_float(prefs.get("min_price")),
                max_price=_safe_float(prefs.get("max_price")),
                brands=prefs.get("brands") or [],
                require_5g=bool(prefs.get("require_5g") or False),
                min_ram=_safe_float(prefs.get("min_ram")),
                min_storage=_safe_float(prefs.get("min_storage")),
                min_year=_safe_float(prefs.get("min_year")),
                max_weight=_safe_float(prefs.get("max_weight")),
                min_screen=_safe_float(prefs.get("min_screen")),
                max_screen=_safe_float(prefs.get("max_screen")),
                require_fast_charge=bool(prefs.get("require_fast_charge") or False),
                top_n=int(prefs.get("top_n") or 10),
                weights=weights,
            )
        except Exception:
            prefs_obj = Preferences(weights=DEFAULT_WEIGHTS)

        df, err = SERVICE.recommend(prefs_obj)
        results: List[Dict[str, Any]] = []
        if not df.empty:
            for _, row in df.iterrows():
                results.append(_row_to_result(row))

        if err and not results:
            if lang == "ar":
                reply = (reply + " " if reply else "") + "لا توجد نتائج ضمن الشروط الحالية."
            else:
                reply = (reply + " " if reply else "") + "No results match the current constraints."

        return _json_response({"reply": reply, "prefs": prefs, "results": results, "lang": lang, "error": ""}, status=200)

    except Exception as e:
        lang = "ar" if re.search(r"[\u0600-\u06FF]", str(request.body)) else "en"
        reply = "صار خطأ بالسيرفر أثناء معالجة الرسالة." if lang == "ar" else "A server error occurred while processing your message."
        return _json_response(
            {"reply": reply, "prefs": _prefs_from_session(request), "results": [], "lang": lang, "error": f"{e}"},
            status=200,
        )
