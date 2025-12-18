from __future__ import annotations

import re
from dataclasses import asdict
from typing import List, Tuple, Dict, Any

from .kb import CATEGORIES, FAQItem, FAQCategory


_AR_RE = re.compile(r"[\u0600-\u06FF]")

def detect_lang(text: str) -> str:
    return "ar" if _AR_RE.search(text or "") else "en"


def _tokenize(text: str) -> List[str]:
    t = (text or "").lower()
    # keep arabic/latin/numbers, split on others
    t = re.sub(r"[^0-9a-z\u0600-\u06FF]+", " ", t)
    toks = [x for x in t.split() if len(x) > 1]
    # very small stopwords
    stop = {"the","and","for","with","this","that","you","your","في","على","من","الى","إلى","عن","شو","كيف","ايش","ليش","بدّي","بدي","بس","من"}
    return [x for x in toks if x not in stop]


def score_item(message: str, item: FAQItem, cat: FAQCategory) -> float:
    msg = message or ""
    score = 0.0

    # 1) regex matches are strongest
    for pat in item.patterns:
        try:
            if re.search(pat, msg, flags=re.IGNORECASE):
                score += 100.0
        except re.error:
            continue

    # 2) keyword overlap (fallback)
    mt = set(_tokenize(msg))
    if mt:
        it = set(_tokenize(item.key.replace("_"," ")))
        it |= set(_tokenize(cat.title_en)) | set(_tokenize(cat.title_ar))
        # also look into a couple answers (cheap signal)
        if item.answers_en:
            it |= set(_tokenize(item.answers_en[0]))
        if item.answers_ar:
            it |= set(_tokenize(item.answers_ar[0]))

        overlap = mt & it
        score += len(overlap) * 2.0

    return score


def retrieve_kb_items(message: str, k: int = 6) -> List[Tuple[FAQCategory, FAQItem, float]]:
    scored: List[Tuple[FAQCategory, FAQItem, float]] = []
    for cat in CATEGORIES:
        for item in cat.items:
            s = score_item(message, item, cat)
            if s > 0:
                scored.append((cat, item, s))
    scored.sort(key=lambda x: x[2], reverse=True)
    return scored[:k]


def build_kb_context(message: str, lang: str | None = None, k: int = 6) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Returns:
      - context string to feed into LLaMA
      - hits metadata for debugging (not required by frontend)
    """
    lang = lang or detect_lang(message)
    hits = retrieve_kb_items(message, k=k)

    meta: List[Dict[str, Any]] = []
    blocks: List[str] = []
    for cat, item, s in hits:
        answers = item.answers_ar if lang == "ar" else item.answers_en
        answers = answers or (item.answers_en or item.answers_ar or [])
        blocks.append(
            "Category: " + (cat.title_ar if lang == "ar" else cat.title_en) + "\n"
            "Intent: " + item.key + "\n"
            "Possible answers:\n- " + "\n- ".join(answers[:4])
        )
        meta.append(
            {
                "category_en": cat.title_en,
                "category_ar": cat.title_ar,
                "key": item.key,
                "score": s,
            }
        )

    if not blocks:
        # still return something for LLaMA
        blocks = [
            "No KB entries matched strongly. If the answer isn't in the KB, say you don't know."
        ]

    context = "\n\n---\n\n".join(blocks)
    return context, meta


def best_kb_fallback_answer(message: str, lang: str | None = None) -> str:
    lang = lang or detect_lang(message)
    hits = retrieve_kb_items(message, k=1)
    if not hits:
        return "لا أملك معلومات كافية من قاعدة المعرفة." if lang == "ar" else "I don't have enough information in the knowledge base."
    _, item, _ = hits[0]
    ans = (item.answers_ar if lang == "ar" else item.answers_en) or (item.answers_en or item.answers_ar)
    return ans[0] if ans else ("لا أملك معلومات كافية من قاعدة المعرفة." if lang == "ar" else "I don't have enough information in the knowledge base.")
