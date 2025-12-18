from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import requests

_JSON_OBJ_RE = re.compile(r"\{[\s\S]*\}")

def _env_bool(name: str, default: str = "0") -> bool:
    return str(os.environ.get(name, default)).strip().lower() in {"1","true","yes","y","on"}

def is_llama_enabled() -> bool:
    # Turn on with USE_LLAMA=1
    return _env_bool("USE_LLAMA", "0")

def _detect_lang(message: str) -> str:
    return "ar" if re.search(r"[\u0600-\u06FF]", message or "") else "en"

def _ollama_url() -> str:
    # Default Ollama local server
    return os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")

def _ollama_model() -> str:
    # Default model tag (you can override)
    return os.environ.get("OLLAMA_MODEL", "llama3.1:8b-instruct").strip()

def _safe_json_loads(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    # Try direct
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    # Try to extract first JSON object from a larger text
    m = _JSON_OBJ_RE.search(text)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        if isinstance(obj, dict):
            return obj
    except Exception:
        return None
    return None

def _post_ollama_chat(messages: List[Dict[str, str]], timeout: int = 30) -> str:
    url = _ollama_url() + "/api/chat"
    payload = {
        "model": _ollama_model(),
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": float(os.environ.get("OLLAMA_TEMPERATURE", "0.2")),
        },
    }
    try:
        r = requests.post(url, json=payload, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        # Ollama returns: { message: { role, content } }
        return (data.get("message") or {}).get("content") or ""
    except Exception:
        return ""

def llama_extract_preferences(
    message: str,
    known_brands: List[str],
    current_prefs: Dict[str, Any],
) -> Tuple[Dict[str, Any], str, str]:
    """Use a local Llama model (via Ollama) to extract preference updates.

    Returns: (updates_dict, reply, lang)
    - updates_dict: only keys to update (omit keys not provided)
    - reply: short assistant response in user's language
    - lang: 'ar' or 'en'
    """
    lang = _detect_lang(message)
    brands_str = ", ".join(sorted(set([b for b in known_brands if b]))[:120])

    system = (
        "You are a strict JSON extractor for a smartphone recommender system. "
        "Your job: read the user's message and output ONE JSON object ONLY. "
        "Do NOT include markdown, explanations, or extra text.\n\n"
        "Schema:\n"
        "{\n"
        "  \"reply\": string,\n"
        "  \"updates\": {\n"
        "    \"min_price\": number|null,\n"
        "    \"max_price\": number|null,\n"
        "    \"brands\": [string],\n"
        "    \"require_5g\": boolean|null,\n"
        "    \"require_fast_charge\": boolean|null,\n"
        "    \"min_ram\": number|null,\n"
        "    \"min_storage\": number|null,\n"
        "    \"min_year\": number|null,\n"
        "    \"max_year\": number|null,\n"
        "    \"min_chip_tier\": number|null,\n"
        "    \"max_weight\": number|null,\n"
        "    \"min_screen\": number|null,\n"
        "    \"max_screen\": number|null,\n"
        "    \"top_n\": number|null\n"
        "  },\n"
        "  \"lang\": \"ar\"|\"en\"\n"
        "}\n\n"
        "Rules:\n"
        "- If a field is NOT mentioned, set it to null in updates (or omit it).\n"
        "- brands must be chosen ONLY from this known list when possible: " + brands_str + "\n"
        "- If the message mentions budget like '200 to 400' treat them as min_price=200 max_price=400 (numbers only).\n"
        "- Never guess values.\n"
        "- reply must be short and helpful in the user's language ('ar' for Arabic, else 'en').\n"
    )

    user = (
        "Current preferences (JSON): " + json.dumps(current_prefs, ensure_ascii=False) + "\n"
        "User message: " + (message or "") + "\n"
    )

    content = _post_ollama_chat(
        [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        timeout=int(os.environ.get("OLLAMA_TIMEOUT", "30")),
    )

    obj = _safe_json_loads(content)
    if not obj:
        # fail gracefully
        reply = "" if lang == "en" else ""
        return {}, reply, lang

    updates = obj.get("updates") or {}
    if not isinstance(updates, dict):
        updates = {}

    # Normalize: remove nulls and invalid keys
    allowed = {
        "min_price","max_price","brands","require_5g","require_fast_charge",
        "min_ram","min_storage","min_year","max_year","min_chip_tier",
        "max_weight","min_screen","max_screen","top_n",
    }
    cleaned: Dict[str, Any] = {}
    for k, v in updates.items():
        if k not in allowed:
            continue
        if v is None:
            continue
        if k == "brands":
            if isinstance(v, list):
                cleaned[k] = [str(x) for x in v if str(x).strip()]
            else:
                continue
        elif k in {"require_5g","require_fast_charge"}:
            cleaned[k] = bool(v)
        else:
            try:
                cleaned[k] = float(v)
                if cleaned[k].is_integer():
                    cleaned[k] = int(cleaned[k])
            except Exception:
                continue

    reply = str(obj.get("reply") or "").strip()
    out_lang = str(obj.get("lang") or lang).strip()
    if out_lang not in {"ar","en"}:
        out_lang = lang

    return cleaned, reply, out_lang

def llama_answer_from_kb(question: str, kb_context: str, lang: str = "en", timeout: float | None = None) -> str:
    """
    Use Ollama LLaMA to answer a question using ONLY the provided KB context.
    If answer is not in context, the model must say it doesn't know (from dataset).
    """
    if not question:
        return ""

    if lang not in {"ar", "en"}:
        lang = "ar" if _detect_lang(question) == "ar" else "en"

    dont_know = "لا أملك هذه المعلومة في قاعدة البيانات." if lang == "ar" else "I don't have that information in my dataset."
    system = (
        "You are a helpful assistant for a smartphone recommender web app.\n"
        "You must answer ONLY using the provided KB context.\n"
        "If the answer is not explicitly supported by the context, reply with exactly: " + dont_know + "\n"
        "Reply in the user's language (" + ("Arabic" if lang == "ar" else "English") + ").\n"
        "Keep the answer concise and practical.\n"
    )

    user = "KB Context:\n" + (kb_context or "") + "\n\nUser question:\n" + question + "\n\nAnswer:"
    content = _post_ollama_chat(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        timeout=int(timeout if timeout is not None else os.environ.get("OLLAMA_TIMEOUT", "2")),
    ).strip()

    # Safety fallback if ollama down
    if not content:
        return dont_know
    return content
