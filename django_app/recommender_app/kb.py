"""
Knowledge Base (KB) for the rule-based chatbot.

Goal:
- Provide a "list of tables" experience (FAQ organized into categories).
- Support ~50 question intents.
- Provide >200 answers total by offering multiple answer variants per intent.

This KB is used by recommender_app/chatbot.py.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")

def detect_lang(text: str) -> str:
    return "ar" if _ARABIC_RE.search(text or "") else "en"

def _pick(answers: List[str], message: str) -> str:
    if not answers:
        return ""
    h = hashlib.sha256((message or "").encode("utf-8")).digest()
    idx = int.from_bytes(h[:2], "big") % len(answers)
    return answers[idx]

@dataclass(frozen=True)
class FAQItem:
    key: str
    patterns: List[str]  # regex patterns
    answers_en: List[str]
    answers_ar: List[str]

@dataclass(frozen=True)
class FAQCategory:
    title_en: str
    title_ar: str
    items: List[FAQItem]

def _rx(*parts: str) -> List[str]:
    return list(parts)

# --- 10 categories × 5 items = 50 items ---
CATEGORIES: List[FAQCategory] = [
    FAQCategory(
        title_en="Price & Budget",
        title_ar="السعر والميزانية",
        items=[
            FAQItem("budget_set", _rx(r"\b(budget|price range|min price|max price)\b", r"\b(من\s*\d+\s*(الى|إلى)\s*\d+)\b"),
                answers_en=[
                    "Tell me your budget like: budget 200 to 400.",
                    "You can set a budget range: min to max (e.g., 200-400).",
                    "Try: price from 300 to 600 (I will filter phones for you).",
                    "Share your budget range and I’ll recommend the best options within it.",
                ],
                answers_ar=[
                    "اكتب الميزانية هيك: ميزانية 200 الى 400.",
                    "بتقدر تحدد رينج سعر (من الى) مثل 200-400.",
                    "جرب: السعر من 300 الى 600 وبفلتر النتائج.",
                    "احكيلي الميزانية (من/الى) وبطلعلك أفضل تلفونات ضمنها.",
                ]
            ),
            FAQItem("currency", _rx(r"\b(usd|jod|inr|jpy|\$|¥|₹)\b", r"\bعملة\b"),
                answers_en=[
                    "Currencies supported: USD ($), JPY (¥/jpy), INR (₹/inr). I convert to USD internally.",
                    "If you write a symbol like ¥ or ₹, I’ll convert the numbers to USD before filtering.",
                    "Use: budget 300 to 600 usd (or jpy/inr).",
                    "I normalize budgets to one currency so recommendations stay consistent.",
                ],
                answers_ar=[
                    "بدعم عملات مثل $ و ¥ و ₹ (وبحوّل داخلياً للـ USD).",
                    "لو كتبت رمز العملة (¥ أو ₹) رح أحول الرقم قبل الفلترة.",
                    "جرب: ميزانية 300 الى 600 usd (أو jpy/inr).",
                    "الفكرة: نوحّد العملة عشان التوصيات تكون صحيحة.",
                ]
            ),
            FAQItem("cheap", _rx(r"\b(cheap|low budget|affordable)\b", r"\b(رخيص|اقتصادي)\b"),
                answers_en=[
                    "For low budget, focus on RAM/Storage balance and avoid very old release years.",
                    "Affordable picks usually prioritize battery + storage over premium cameras.",
                    "Tell me your max budget and whether 5G is required.",
                    "For cheap phones, I recommend filtering by min RAM (6GB) and storage (128GB).",
                ],
                answers_ar=[
                    "للتلفونات الاقتصادية ركّز على توازن رام/تخزين وتجنّب السنوات القديمة.",
                    "بالغالب الرخيص بيعطي بطارية وتخزين أفضل من كاميرا فلاجشيب.",
                    "احكيلي الحد الأعلى للميزانية وهل بدك 5G.",
                    "للرخيص أنصح تحدد أقل رام 6GB وتخزين 128GB.",
                ]
            ),
            FAQItem("expensive", _rx(r"\b(flagship|premium|high end|expensive)\b", r"\b(فلاجشيب|رائد|غالي)\b"),
                answers_en=[
                    "For flagship phones, set a higher budget and add constraints like AMOLED + 5G.",
                    "Premium choices often excel in display and cameras; specify your priorities.",
                    "Tell me your max budget and whether you want the latest release year.",
                    "To get high-end results: budget 800 to 1500, 5g, amoled, fast charge.",
                ],
                answers_ar=[
                    "للفلاجشيب ارفع الميزانية وحدد شروط مثل AMOLED و 5G.",
                    "الفئة الغالية بتميز بالشاشة والكاميرا؛ احكيلي أولوياتك.",
                    "احكيلي الحد الأعلى وهل بدك أحدث سنة إصدار.",
                    "جرب: ميزانية 800 الى 1500 + 5g + amoled + شحن سريع.",
                ]
            ),
            FAQItem("why_no_results", _rx(r"no results|0 results|doesn.?t exist|لا توجد نتائج|ما في نتائج|لا يوجد"),
                answers_en=[
                    "No results usually means your constraints are too strict. Try widening the budget or reducing required features.",
                    "Try removing one condition (e.g., 5G) or increasing max price.",
                    "Sometimes the dataset has limited entries. Increase top_n or loosen min RAM/storage.",
                    "Send me your exact constraints and I’ll suggest the smallest change to get matches.",
                ],
                answers_ar=[
                    "عدم وجود نتائج غالباً يعني الشروط صعبة. وسّع الميزانية أو خفف شرط.",
                    "جرب تشيل شرط واحد (مثل 5G) أو ترفع الحد الأعلى للسعر.",
                    "أحياناً الداتا سيت محدودة؛ خفف الرام/التخزين أو زيد top_n.",
                    "ابعثلي شروطك بالضبط وبقترح أقل تغيير عشان تطلع نتائج.",
                ]
            ),
        ],
    ),
    FAQCategory(
        title_en="Network & 5G",
        title_ar="الشبكة و 5G",
        items=[
            FAQItem("require_5g", _rx(r"\b5g\b", r"\b(يدعم 5g|بدّي 5g)\b"),
                answers_en=[
                    "If you want 5G, say: 5g required (or just write 5g).",
                    "I can filter only 5G phones. Add: budget, ram, storage for better results.",
                    "5G availability depends on the dataset. If no results, loosen another constraint.",
                    "Try: budget 300 to 600, 5g, ram 6, storage 128.",
                ],
                answers_ar=[
                    "لو بدك 5G اكتب: 5g أو (بدّي 5g).",
                    "بقدر أفلتر تلفونات 5G فقط؛ زيد ميزانية/رام/تخزين لتحسين النتائج.",
                    "توفّر 5G حسب الداتا سيت؛ لو ما طلع نتائج خفف شرط ثاني.",
                    "جرب: ميزانية 300 الى 600، 5g، رام 6، تخزين 128.",
                ]
            ),
            FAQItem("lte", _rx(r"\b(lte|4g)\b", r"\b(4g|lte)\b"),
                answers_en=[
                    "If 5G is not important, you can allow 4G/LTE to get more options in the same budget.",
                    "Try removing the 5G constraint; it often increases results.",
                    "LTE is fine for most apps; the biggest impact is coverage and plan.",
                    "Tell me your budget and I’ll find the best LTE phones there.",
                ],
                answers_ar=[
                    "إذا 5G مو مهم، خلي 4G/LTE عشان تزيد الخيارات ضمن نفس الميزانية.",
                    "شيل شرط 5G وغالباً بتزيد النتائج.",
                    "LTE كافي لمعظم الاستخدام؛ الأهم التغطية وباقة الانترنت.",
                    "احكيلي ميزانيتك وبطلعلك أفضل تلفونات LTE ضمنها.",
                ]
            ),
            FAQItem("dual_sim", _rx(r"dual\s*sim|two\s*sims|شريحتين|دوال سيم"),
                answers_en=[
                    "If your dataset includes SIM info, I can filter by dual-SIM. If not, I’ll ignore it safely.",
                    "Dual-SIM support varies by region; confirm with the official specs for the final choice.",
                    "Tell me the exact phrase you want to filter by (dual sim / esim).",
                    "Many mid-range phones support dual-SIM; budget + storage matters more here.",
                ],
                answers_ar=[
                    "لو الداتا سيت فيها معلومات SIM بقدر أفلتر شريحتين؛ وإذا لا بتجاهل الشرط بدون كسر.",
                    "دعم الشريحتين بختلف حسب المنطقة؛ تأكد من المواصفات الرسمية قبل الشراء.",
                    "اكتبلي هل بدك dual sim أو eSIM.",
                    "كثير فئات متوسطة بتدعم شريحتين؛ ركز على الميزانية والتخزين.",
                ]
            ),
            FAQItem("wifi", _rx(r"wifi|واي\s*فاي|واي فاي"),
                answers_en=[
                    "Wi‑Fi specs are usually not in this dataset. I’ll focus on budget/performance/camera instead.",
                    "If you need Wi‑Fi 6/6E, we can add that column later to the dataset.",
                    "Tell me your budget and I’ll recommend strong overall devices.",
                    "Wi‑Fi is common; the bigger differentiators are chipset, RAM, and storage.",
                ],
                answers_ar=[
                    "مواصفات الواي فاي غالباً مش موجودة بالداتا سيت؛ بركز على الأداء/السعر/الكاميرا.",
                    "لو بدك Wi‑Fi 6/6E بنقدر نضيف عمود للداتا سيت لاحقاً.",
                    "احكيلي ميزانيتك وبطلعلك الأفضل بشكل عام.",
                    "الواي فاي موجود بمعظم الأجهزة؛ الفرق الأكبر بالمعالج والرام والتخزين.",
                ]
            ),
            FAQItem("carrier", _rx(r"carrier|network band|bands|تردد|شبكات"),
                answers_en=[
                    "Network band support is not guaranteed in the dataset; always verify bands with the official specs.",
                    "Tell me your country/carrier and we can add band filtering if we enrich the dataset.",
                    "For now, I can filter by 5G/4G only (if available) and other specs.",
                    "Bands are critical for coverage; after picking a phone, confirm it supports your bands.",
                ],
                answers_ar=[
                    "ترددات الشبكات غالباً مش مضمونة بالداتا سيت؛ لازم تتأكد من المواصفات الرسمية.",
                    "احكيلي الدولة/الشركة وبنقدر نغني الداتا سيت ونضيف band filtering.",
                    "حالياً بفلتر 5G/4G (إذا موجود) وباقي المواصفات.",
                    "الترددات مهمة للتغطية؛ بعد اختيار الجهاز تأكد يدعم تردداتك.",
                ]
            ),
        ],
    ),
    FAQCategory(
        title_en="Memory (RAM/Storage)",
        title_ar="الذاكرة (RAM/Storage)",
        items=[
            FAQItem("ram", _rx(r"\bram\b", r"\b(رام|الرام)\b"),
                answers_en=[
                    "Tell me minimum RAM like: ram 6 (or ram >= 8).",
                    "For smooth multitasking, 6GB is the minimum; 8GB+ is better.",
                    "If you game a lot, choose higher RAM and a recent chipset.",
                    "Try: budget 300 to 600, ram 8, storage 256.",
                ],
                answers_ar=[
                    "حدد أقل رام هيك: رام 6 (أو رام 8).",
                    "للاستخدام السلس أقل شيء 6GB؛ الأفضل 8GB+.",
                    "للألعاب اختار رام أعلى ومعالج أحدث.",
                    "جرب: ميزانية 300 الى 600، رام 8، تخزين 256.",
                ]
            ),
            FAQItem("storage", _rx(r"storage|\brom\b|internal\s*memory|تخزين|مساحة"),
                answers_en=[
                    "Tell me minimum storage like: storage 128 (or 256).",
                    "If you take lots of photos/videos, 256GB is safer than 128GB.",
                    "Storage speed also matters (UFS), but we can add that later if needed.",
                    "Try: storage 128, ram 6, 5g, budget 200 to 400.",
                ],
                answers_ar=[
                    "حدد أقل تخزين: تخزين 128 (أو 256).",
                    "للصور والفيديو الأفضل 256GB بدل 128GB.",
                    "سرعة التخزين مهمة (UFS) وبنقدر نضيفها لاحقاً.",
                    "جرب: تخزين 128، رام 6، 5g، ميزانية 200 الى 400.",
                ]
            ),
            FAQItem("sd_card", _rx(r"micro\s*sd|sd\s*card|ذاكرة خارجية|كرت ذاكرة"),
                answers_en=[
                    "SD card support may not be in the dataset. If it matters, we can enrich the data to include it.",
                    "Many flagship phones removed microSD; mid-range devices sometimes keep it.",
                    "If you need expandable storage, tell me and I’ll prioritize models known for it (manual check).",
                    "After choosing a phone, confirm microSD in the official specs.",
                ],
                answers_ar=[
                    "دعم الذاكرة الخارجية غالباً مش موجود بالداتا سيت؛ بنقدر نضيفه بالتغنية.",
                    "كثير فلاجشيب شالوا microSD؛ الفئات المتوسطة أحياناً بتدعمه.",
                    "لو مهم عندك expandable storage احكيلي وبساعدك باختيار مناسب (مع تحقق يدوي).",
                    "بعد اختيار الجهاز تأكد من microSD بالمواصفات الرسمية.",
                ]
            ),
            FAQItem("combo", _rx(r"ram\s*\d+.*storage\s*\d+|\d+\s*gb\s*ram.*\d+\s*gb", r"رام\s*\d+.*تخزين\s*\d+"),
                answers_en=[
                    "Great — RAM + Storage together makes filtering much more accurate.",
                    "Perfect. Share budget too so I can pick the best scored phones.",
                    "That combo will narrow results nicely. If you get no results, loosen one side.",
                    "Add 5G or screen type if you want even more targeted recommendations.",
                ],
                answers_ar=[
                    "ممتاز — رام + تخزين مع بعض بخلي الفلترة أدق.",
                    "تمام. كمان احكيلي الميزانية عشان أطلع الأعلى تقييم.",
                    "هاي الشروط بتضيق النتائج؛ إذا ما طلع شيء خفف واحد منهم.",
                    "زيد 5G أو نوع الشاشة إذا بدك توصية أدق.",
                ]
            ),
            FAQItem("speed", _rx(r"ufs|storage\s*speed|سرعة\s*التخزين"),
                answers_en=[
                    "Storage speed (UFS/eMMC) is not always in the dataset. We can add it later as an enrichment step.",
                    "If you care about speed, prioritize recent release year + higher performance score.",
                    "For daily use, 6/128 is OK; for power users, 8/256 and newer chipset is better.",
                    "Tell me your use case (gaming, camera, battery) and I’ll tune the weights.",
                ],
                answers_ar=[
                    "سرعة التخزين (UFS/eMMC) مش دائماً موجودة بالداتا سيت؛ بنقدر نضيفها لاحقاً.",
                    "إذا بدك سرعة، ركّز على سنة إصدار حديثة + أداء أعلى.",
                    "للاستخدام اليومي 6/128 كافي؛ للأقوى 8/256 ومعالج أحدث أفضل.",
                    "احكيلي استخدامك (ألعاب/كاميرا/بطارية) وبظبط الأوزان.",
                ]
            ),
        ],
    ),
    FAQCategory(
        title_en="Display",
        title_ar="الشاشة",
        items=[
            FAQItem("amoled", _rx(r"amoled|oled|super\s*amoled|اموليد|oled"),
                answers_en=[
                    "AMOLED gives deeper blacks and better contrast. Want AMOLED only?",
                    "If you prefer AMOLED, tell me your budget too so results stay realistic.",
                    "AMOLED is great for media. Combine it with 5G and min RAM for best picks.",
                    "Try: budget 300 to 800, amoled, 5g, ram 8.",
                ],
                answers_ar=[
                    "AMOLED بتعطي سواد أعمق وتباين أعلى. بدك AMOLED فقط؟",
                    "إذا بدك AMOLED احكيلي ميزانيتك عشان النتائج تكون منطقية.",
                    "AMOLED ممتازة للميديا. اربطها مع 5G ورام لنتائج أفضل.",
                    "جرب: ميزانية 300 الى 800، amoled، 5g، رام 8.",
                ]
            ),
            FAQItem("lcd", _rx(r"lcd|ips|ltps|lcd\b|ips\b|شاشة\s*lcd|ips"),
                answers_en=[
                    "LCD/IPS can still be good, especially at low budgets.",
                    "If budget is tight, LCD is often acceptable; focus on battery and RAM.",
                    "Tell me your budget and I’ll pick the best value options.",
                    "If you want high brightness outdoors, some LCD panels perform well too.",
                ],
                answers_ar=[
                    "شاشات LCD/IPS ممكن تكون ممتازة خصوصاً للميزانيات القليلة.",
                    "إذا ميزانيتك محدودة، LCD مقبولة؛ ركّز على البطارية والرام.",
                    "احكيلي ميزانيتك وبطلعلك أفضل قيمة مقابل السعر.",
                    "للإضاءة الخارجية بعض شاشات LCD بتكون قوية كمان.",
                ]
            ),
            FAQItem("screen_size", _rx(r"screen\s*size|inch|\b6\.?\d\b|حجم\s*الشاشة|انش"),
                answers_en=[
                    "Tell me your preferred screen size range (e.g., 6.1 to 6.7 inches).",
                    "Bigger screens are better for media; smaller screens are easier one-handed.",
                    "If you want compact phones, set max screen size and weight.",
                    "Try: screen 6.1 to 6.5, weight max 190.",
                ],
                answers_ar=[
                    "حدد رينج حجم الشاشة (مثلاً 6.1 الى 6.7 انش).",
                    "الشاشات الكبيرة أفضل للميديا؛ الصغيرة أسهل بيد وحدة.",
                    "للأجهزة الصغيرة حدد حد أعلى للشاشة والوزن.",
                    "جرب: شاشة 6.1 الى 6.5، وزن حد أقصى 190.",
                ]
            ),
            FAQItem("refresh_rate", _rx(r"\b(90hz|120hz|144hz|refresh)\b", r"(90|120|144)\s*hz|تردد"),
                answers_en=[
                    "High refresh rate (90/120Hz) feels smoother, especially in scrolling and gaming.",
                    "Refresh rate may not be present in the dataset; we can enrich it later.",
                    "If you care about smoothness, increase the performance weight and pick newer phones.",
                    "Tell me: gaming or normal use? I’ll adjust the scoring weights.",
                ],
                answers_ar=[
                    "تردد عالي (90/120Hz) بخلي الحركة أنعم خصوصاً للسكرول والألعاب.",
                    "التردد مش دائماً موجود بالداتا سيت؛ بنقدر نضيفه لاحقاً.",
                    "للسلاسة زيد وزن الأداء واختار سنة إصدار أحدث.",
                    "احكيلي استخدامك (ألعاب ولا عادي) وبظبط الأوزان.",
                ]
            ),
            FAQItem("hdr", _rx(r"hdr|dolby|wide\s*color|اچ\s*دي\s*ار|دولبي"),
                answers_en=[
                    "HDR/Dolby info is usually not in basic datasets. We can add it via enrichment.",
                    "If you care about media, prioritize AMOLED + higher brightness + newer models.",
                    "Give me your budget and I’ll recommend media-focused picks.",
                    "After selecting a phone, verify HDR support in official specs.",
                ],
                answers_ar=[
                    "معلومات HDR/Dolby غالباً مش بالداتا سيت؛ بنقدر نضيفها بالتغنية.",
                    "للميديا ركّز على AMOLED + سطوع أعلى + موديلات أحدث.",
                    "احكيلي ميزانيتك وبطلعلك خيارات مناسبة للمشاهدة.",
                    "بعد الاختيار تأكد من دعم HDR بالمواصفات الرسمية.",
                ]
            ),
        ],
    ),
    FAQCategory(
        title_en="Battery & Charging",
        title_ar="البطارية والشحن",
        items=[
            FAQItem("battery", _rx(r"battery|mah|بطارية|mAh"),
                answers_en=[
                    "Tell me your minimum battery like: battery 4500 (mAh).",
                    "For heavy use, aim for 5000mAh+ and efficient chipset.",
                    "If you care about battery most, I can increase the battery weight.",
                    "Try: battery 5000, ram 6, storage 128, budget 200 to 400.",
                ],
                answers_ar=[
                    "حدد أقل بطارية: بطارية 4500 (mAh).",
                    "للاستخدام الثقيل الأفضل 5000mAh+ ومعالج كفؤ.",
                    "إذا البطارية أهم شيء، بقدر أرفع وزن البطارية بالسكور.",
                    "جرب: بطارية 5000، رام 6، تخزين 128، ميزانية 200 الى 400.",
                ]
            ),
            FAQItem("fast_charge", _rx(r"fast\s*charge|charging|watt|شحن\s*سريع|واط"),
                answers_en=[
                    "Fast charging is great. If the dataset has it, I can filter; otherwise we can add it later.",
                    "Tell me your minimum charging speed (e.g., 45W, 65W).",
                    "Fast charge often matters more than a tiny battery size difference.",
                    "For charging-focused picks: budget 300 to 800, fast charge, battery 4500+.",
                ],
                answers_ar=[
                    "الشحن السريع مهم. إذا موجود بالداتا سيت بفلتره؛ وإذا لا بنضيفه لاحقاً.",
                    "حدد أقل سرعة شحن (مثلاً 45W أو 65W).",
                    "أحياناً الشحن السريع أهم من فرق بسيط بحجم البطارية.",
                    "لخيارات الشحن: ميزانية 300 الى 800 + شحن سريع + بطارية 4500+.",
                ]
            ),
            FAQItem("wireless", _rx(r"wireless\s*charge|qi|شحن\s*لاسلكي|qi"),
                answers_en=[
                    "Wireless charging is usually a premium feature. Tell me your budget and I’ll aim for it.",
                    "It may not be in the dataset; we can enrich it if needed.",
                    "If wireless charging is required, expect fewer results at lower budgets.",
                    "After choosing a phone, verify Qi support from official sources.",
                ],
                answers_ar=[
                    "الشحن اللاسلكي غالباً ميزة بالفئات العليا. احكيلي ميزانيتك وبحاول.",
                    "ممكن ما يكون موجود بالداتا سيت؛ بنقدر نضيفه بالتغنية.",
                    "إذا الشحن اللاسلكي شرط، توقّع نتائج أقل بالميزانيات الصغيرة.",
                    "بعد الاختيار تأكد من دعم Qi بالمواصفات الرسمية.",
                ]
            ),
            FAQItem("battery_health", _rx(r"battery\s*health|cycle|عمر\s*البطارية|صحة\s*البطارية"),
                answers_en=[
                    "Battery health depends on usage and age. Prefer newer release years for better longevity.",
                    "If you buy used phones, battery health is a key check outside the dataset.",
                    "For longevity: pick efficient chipset + moderate heat + good charging habits.",
                    "Tell me if the phone is new or used; recommendations differ.",
                ],
                answers_ar=[
                    "صحة البطارية تعتمد على الاستخدام والعمر؛ الأفضل تختار سنة إصدار أحدث.",
                    "للأجهزة المستعملة لازم تفحص صحة البطارية خارج الداتا سيت.",
                    "للعمر: معالج كفؤ + حرارة أقل + عادات شحن جيدة.",
                    "احكيلي الجهاز جديد ولا مستعمل عشان التوصية تختلف.",
                ]
            ),
            FAQItem("powerbank", _rx(r"power\s*bank|شاحن\s*متنقل|باور\s*بانك"),
                answers_en=[
                    "If you rely on a power bank, prioritize fast charging and USB‑C PD support.",
                    "Power banks are a workaround; better battery + efficient chipset is best.",
                    "Tell me your usage hours per day; I’ll prioritize battery accordingly.",
                    "You can also relax battery constraints and pick a better camera/performance phone.",
                ],
                answers_ar=[
                    "إذا بتستخدم باور بانك كثير ركّز على الشحن السريع وUSB‑C PD.",
                    "الباور بانك حل، لكن الأفضل بطارية أكبر ومعالج كفؤ.",
                    "احكيلي كم ساعة استخدام يومياً وبظبط وزن البطارية.",
                    "كمان ممكن تخفف شرط البطارية وتختار كاميرا/أداء أفضل.",
                ]
            ),
        ],
    ),
    FAQCategory(
        title_en="Camera",
        title_ar="الكاميرا",
        items=[
            FAQItem("camera", _rx(r"camera|mp\b|megapixel|كاميرا|ميجا"),
                answers_en=[
                    "Tell me if you care about photos, video, or both; I’ll prioritize camera score.",
                    "More MP isn’t always better. Lens quality and processing matter a lot.",
                    "If you want best camera, raise budget and prefer newer models.",
                    "Try: budget 500 to 1200, camera priority, amoled, 5g.",
                ],
                answers_ar=[
                    "احكيلي إذا بدك صور ولا فيديو ولا الاثنين وبعطي الكاميرا وزن أعلى.",
                    "مش كل ما زادت الميجا كانت أفضل؛ الجودة والمعالجة أهم.",
                    "لأفضل كاميرا ارفع الميزانية واختر موديلات أحدث.",
                    "جرب: ميزانية 500 الى 1200 + أولوية كاميرا + amoled + 5g.",
                ]
            ),
            FAQItem("night", _rx(r"night|low\s*light|dark|ليل|إضاءة\s*ضعيفة"),
                answers_en=[
                    "For night photos, sensor size + OIS + processing matter more than MP.",
                    "We can approximate using camera score, but official reviews are the best.",
                    "Tell me your budget and I’ll pick camera-focused models.",
                    "If you need night video, prioritize flagship chipsets and stabilization.",
                ],
                answers_ar=[
                    "للليل: حجم المستشعر + تثبيت OIS + المعالجة أهم من الميجا.",
                    "أقدر أقرّب بالكاميرا سكورو لكن المراجعات الرسمية أفضل.",
                    "احكيلي ميزانيتك وبطلعلك خيارات كاميرا قوية.",
                    "للفيديو الليلي ركّز على معالج قوي وتثبيت.",
                ]
            ),
            FAQItem("selfie", _rx(r"selfie|front\s*camera|سيلفي|كاميرا\s*أمامية"),
                answers_en=[
                    "Selfie quality depends on sensor and processing; tell me if you want wide selfie too.",
                    "If selfies matter, I can keep camera weight higher in scoring.",
                    "Give me a budget and minimum RAM; I’ll recommend good selfie phones.",
                    "For video calls, stable exposure and autofocus help a lot.",
                ],
                answers_ar=[
                    "جودة السيلفي تعتمد على المستشعر والمعالجة؛ بدك wide selfie كمان؟",
                    "إذا السيلفي مهم، بخلي وزن الكاميرا أعلى بالسكور.",
                    "اعطني ميزانية وأقل رام وبطلعلك تلفونات سيلفي ممتازة.",
                    "لمكالمات الفيديو، ثبات الإضاءة والأوتوفوكس مهمين.",
                ]
            ),
            FAQItem("zoom", _rx(r"zoom|telephoto|بيريسكوب|زووم|تقريب"),
                answers_en=[
                    "Zoom needs telephoto/periscope lens; it’s mostly in premium phones.",
                    "The dataset may not include zoom lens type; we can add it with enrichment.",
                    "If zoom is critical, expect higher budget and fewer options.",
                    "After picking a phone, verify optical zoom specs officially.",
                ],
                answers_ar=[
                    "الزووم الحقيقي يحتاج عدسة Telephoto/Periscope وغالباً بالفئات العليا.",
                    "الداتا سيت ممكن ما فيها نوع العدسة؛ بنقدر نضيفها بالتغنية.",
                    "إذا الزووم شرط مهم، توقّع ميزانية أعلى وخيارات أقل.",
                    "بعد الاختيار تأكد من optical zoom بالمواصفات الرسمية.",
                ]
            ),
            FAQItem("video", _rx(r"video|4k|stabilization|ois|فيديو|تثبيت|4k"),
                answers_en=[
                    "For video, stabilization + chipset matters a lot.",
                    "If you want 4K60, aim for higher budget models.",
                    "Tell me if you film indoors/outdoors and your budget.",
                    "We can tune weights: more camera + performance for better video.",
                ],
                answers_ar=[
                    "للفيديو، التثبيت + المعالج مهمين جداً.",
                    "لو بدك 4K60 غالباً تحتاج فئة أعلى.",
                    "احكيلي بتصور داخل/خارج وميزانيتك.",
                    "بنقدر نرفع وزن الكاميرا والأداء لتحسين الفيديو.",
                ]
            ),
        ],
    ),
    FAQCategory(
        title_en="Performance & Gaming",
        title_ar="الأداء والألعاب",
        items=[
            FAQItem("gaming", _rx(r"gaming|game|fps|pubg|cod|ألعاب|ببجي|كود"),
                answers_en=[
                    "For gaming: prioritize performance score + RAM + good cooling; AMOLED helps too.",
                    "Tell me your budget and minimum RAM; I’ll pick gaming-friendly phones.",
                    "If you want stable FPS, prefer newer chipsets and avoid very heavy phones if heat is an issue.",
                    "Try: budget 400 to 900, ram 8, 5g, performance priority.",
                ],
                answers_ar=[
                    "للألعاب: ركّز على الأداء + رام + تبريد؛ وAMOLED بتفيد.",
                    "احكيلي الميزانية وأقل رام وبطلعلك خيارات ألعاب قوية.",
                    "للـ FPS الثابت اختار معالج أحدث وتجنب الأجهزة اللي تسخن كثير.",
                    "جرب: ميزانية 400 الى 900، رام 8، 5g، أولوية أداء.",
                ]
            ),
            FAQItem("chipset", _rx(r"chipset|snapdragon|dimensity|exynos|معالج|سنابدراجون|ميدياتك"),
                answers_en=[
                    "Chipset names may appear in the dataset; if not, we use performance score as a proxy.",
                    "Tell me which chipset family you prefer and your budget.",
                    "Performance score is the safest way to compare across brands.",
                    "If you want best value, mid-range Snapdragon/Dimensity often wins.",
                ],
                answers_ar=[
                    "أسماء المعالجات قد تكون موجودة؛ وإذا لا بنعتمد على performance score.",
                    "احكيلي نوع المعالج اللي بتفضله وميزانيتك.",
                    "performance score هو أفضل طريقة مقارنة بين الماركات.",
                    "لأفضل قيمة، معالجات الفئة المتوسطة غالباً ممتازة.",
                ]
            ),
            FAQItem("heat", _rx(r"heat|overheat|temperature|سخونة|حرارة"),
                answers_en=[
                    "Heat depends on chipset + design + workload. Prefer efficient chipsets and avoid extreme fast charging while gaming.",
                    "If you game long sessions, consider slightly heavier phones with better cooling.",
                    "Tell me your top 2 priorities (gaming/battery/camera).",
                    "We can reduce performance weight a bit and increase battery/display depending on your needs.",
                ],
                answers_ar=[
                    "السخونة تعتمد على المعالج والتصميم والاستخدام. اختار معالج كفؤ وتجنب الشحن السريع أثناء اللعب.",
                    "للجلسات الطويلة ممكن الأجهزة الأثقل تبريدها أفضل.",
                    "احكيلي أهم أولويتين (ألعاب/بطارية/كاميرا).",
                    "بنقدر نضبط الأوزان حسب استخدامك.",
                ]
            ),
            FAQItem("benchmark", _rx(r"benchmark|antutu|geekbench|بنشمرك|انتوتو|جيك"),
                answers_en=[
                    "Benchmarks are useful, but real experience matters too. I use a combined score to rank options.",
                    "If you want, we can enrich the dataset with benchmark numbers later.",
                    "Tell me your budget and whether gaming is the main purpose.",
                    "For smooth UI, even midrange scores can be enough if RAM/storage are good.",
                ],
                answers_ar=[
                    "البنشمارك مفيد لكن التجربة الواقعية مهمة. النظام يستخدم سكور مجمّع للتصنيف.",
                    "بنقدر نغني الداتا سيت بأرقام بنشمارك لاحقاً.",
                    "احكيلي ميزانيتك وهل الألعاب الهدف الرئيسي.",
                    "لسلاسة الاستخدام حتى الفئة المتوسطة كافية مع رام/تخزين مناسب.",
                ]
            ),
            FAQItem("performance_weight", _rx(r"weights|weight\s*performance|أوزان|وزن\s*الأداء"),
                answers_en=[
                    "We score phones using weighted features (performance, camera, battery, display, year, weight).",
                    "If you tell me your priority, I’ll suggest better weights.",
                    "For gaming: increase performance weight; for travel: increase battery weight.",
                    "Weights make the ranking explainable — not a black box.",
                ],
                answers_ar=[
                    "السكور مبني على أوزان للميزات (أداء/كاميرا/بطارية/شاشة/سنة/وزن).",
                    "احكيلي أولويتك وبقترح أوزان أنسب.",
                    "للألعاب زيد وزن الأداء؛ للسفر زيد وزن البطارية.",
                    "الأوزان بتخلي الترتيب مفهوم ومش صندوق أسود.",
                ]
            ),
        ],
    ),
    FAQCategory(
        title_en="Project & How It Works",
        title_ar="المشروع وكيف يشتغل",
        items=[
            FAQItem("what_is_this", _rx(r"what\s+is\s+this|about\s+project|مشروع\s*شو|شو\s*هذا"),
                answers_en=[
                    "This is a Django web app: a rule-based chatbot updates preferences and a recommender ranks phones from a CSV dataset.",
                    "You type your needs (budget/5G/RAM/etc.), the backend filters + scores phones, then returns top recommendations.",
                    "It’s a complete mini-system: UI + API + scoring engine + explainable results.",
                    "The chatbot is not an external API — it runs locally inside Django (fast + private).",
                ],
                answers_ar=[
                    "هذا نظام Django: شات بوت rule-based بحدّث تفضيلاتك، ومحرك توصية برتّب التلفونات من CSV.",
                    "بتكتب احتياجاتك (ميزانية/5G/رام...) والبك اند بفلتر وبحسب سكور ويرجع أفضل النتائج.",
                    "هو سيستم كامل: واجهة + API + محرك سكور + نتائج قابلة للشرح.",
                    "الشات بوت مش API خارجي؛ شغال محلياً داخل Django (سريع وخصوصية).",
                ]
            ),
            FAQItem("dataset", _rx(r"dataset|csv|data\s*file|داتا\s*سيت|ملف\s*csv"),
                answers_en=[
                    "The recommender reads phones from a CSV file, cleans columns, then computes comparable numeric features.",
                    "If the dataset has missing values, we fill/clean them to avoid crashes and weird results.",
                    "You can swap the CSV with another one as long as columns are mapped in engine.py.",
                    "If you want more accurate results, we can enrich the dataset with extra columns (camera, charging, bands...).",
                ],
                answers_ar=[
                    "محرك التوصية بقرأ البيانات من CSV وبنظف الأعمدة وبحوّلها لأرقام قابلة للمقارنة.",
                    "لو في قيم ناقصة بنعالجها عشان ما يصير كراش أو نتائج غريبة.",
                    "بتقدر تبدّل CSV بشرط mapping الأعمدة داخل engine.py.",
                    "لنتائج أدق بنقدر نغني الداتا سيت بأعمدة إضافية (كاميرا/شحن/ترددات...).",
                ]
            ),
            FAQItem("api_endpoints", _rx(r"api|endpoint|url|مسار|روابط"),
                answers_en=[
                    "Main endpoints: GET / (home), POST /api/recommend, POST /api/chat.",
                    "The UI uses fetch() to call the backend APIs and updates results dynamically.",
                    "If the chatbot shows 'Error contacting server', check the Django console logs for errors.",
                    "The API always responds with JSON so the frontend can reliably parse it.",
                ],
                answers_ar=[
                    "المسارات الأساسية: GET / (الرئيسية)، POST /api/recommend، POST /api/chat.",
                    "الواجهة تستخدم fetch لاستدعاء الـ APIs وتحديث النتائج مباشرة.",
                    "إذا ظهر Error contacting server شوف لوج Django بالترمينال.",
                    "الـ API بيرجع JSON دائماً عشان الواجهة ما تتعطل.",
                ]
            ),
            FAQItem("workflow", _rx(r"workflow|flow|how\s+it\s+works|وورك\s*فلو|كيف\s*بمشي"),
                answers_en=[
                    "Workflow: UI → /api/chat parses message → updates session prefs → calls recommender → returns JSON → UI renders cards + updates 3D.",
                    "The key idea: keep user preferences in session so recommendations evolve over the conversation.",
                    "We separate concerns: chatbot parsing (chatbot.py), scoring engine (engine.py), web endpoints (views.py).",
                    "This design is easy to extend: add new constraints in Preferences, then update parsing + scoring.",
                ],
                answers_ar=[
                    "الوورك فلو: واجهة → /api/chat يقرأ الرسالة → يحدث prefs بالسيشن → يشغّل التوصية → يرجع JSON → الواجهة تعرض النتائج وتحدث 3D.",
                    "الفكرة: نحفظ تفضيلات المستخدم بالسيشن عشان التوصيات تتطور مع الحوار.",
                    "فصلنا المسؤوليات: parsing بالشات بوت، scoring بالانجن، endpoints بالـ views.",
                    "التصميم قابل للتوسعة: أضف شرط جديد بالـ Preferences ثم parsing + scoring.",
                ]
            ),
            FAQItem("security", _rx(r"security|csrf|session|أمان|سيشن|csrf"),
                answers_en=[
                    "The APIs are CSRF-exempt for simplicity in this demo; in production, you should use CSRF tokens or JWT.",
                    "Sessions store preferences only (not passwords). Django signs the session cookie.",
                    "For a real deployment, enable HTTPS and set secure cookie settings.",
                    "You can also add rate limiting to protect the chatbot endpoint.",
                ],
                answers_ar=[
                    "الـ APIs هنا CSRF-exempt للتبسيط؛ بالإنتاج لازم تستخدم CSRF token أو JWT.",
                    "السيشن يخزن تفضيلات فقط؛ وDjango بوقع الكوكي.",
                    "للديبلوي الحقيقي فعّل HTTPS وإعدادات كوكي آمنة.",
                    "بنقدر نضيف rate limiting لحماية endpoint الشات.",
                ]
            ),
        ],
    ),
    FAQCategory(
        title_en="Troubleshooting",
        title_ar="حل المشاكل",
        items=[
            FAQItem("error_contacting", _rx(r"error\s+contacting\s+server|network\s+error|\b500\b|\b403\b|خطأ\s*سيرفر|مش\s*راضي|مشكلة\s*(بالسيرفر|بالشبكة)"),
                answers_en=[
                    "If you see 'Error contacting server', open the Django console — it usually shows the real exception.",
                    "Make sure you opened the site from Django (http://127.0.0.1:8000/), not file://.",
                    "Check that /api/chat returns JSON (use browser devtools Network tab).",
                    "If the response is HTML, it means a server error page; read the console traceback to fix it.",
                ],
                answers_ar=[
                    "إذا ظهر Error contacting server افتح الكونسول تبع Django بالترمينال لأنه فيه الخطأ الحقيقي.",
                    "تأكد فاتح الموقع من Django (http://127.0.0.1:8000/) مش file://.",
                    "شيك إن /api/chat برجع JSON (من Network tab).",
                    "لو الرد HTML يعني صفحة خطأ؛ اقرأ traceback بالترمينال.",
                ]
            ),
            FAQItem("images_missing", _rx(r"no\s*image|missing\s*image|صورة\s*مش\s*طالعة|الصور\s*مش"),
                answers_en=[
                    "If phone photos are missing, the dataset image URLs might be empty; a placeholder will be used.",
                    "For local images, ensure files are inside static/ and the URLs are correct.",
                    "Some remote image links block hotlinking (CORS). In that case, download images locally.",
                    "Tell me which phone row has missing image and I’ll show how to map it correctly.",
                ],
                answers_ar=[
                    "إذا الصور ما بتطلع، ممكن روابط الصور بالداتا سيت فاضية؛ النظام بحط placeholder.",
                    "للصور المحلية لازم تكون داخل static/ والرابط صحيح.",
                    "بعض الروابط تمنع العرض (CORS)؛ الحل تنزيل الصور محلياً.",
                    "احكيلي أي تلفون مش طالع صورته وبعطيك طريقة الربط الصحيحة.",
                ]
            ),
            FAQItem("3d_not_working", _rx(r"3d\s*not|not\s*3d|ثري\s*دي\s*مش|3d\s*preview"),
                answers_en=[
                    "The 3D preview uses a CSS 3D cube you can rotate by dragging with the mouse.",
                    "If it looks flat, ensure CSS is loaded and the browser supports 3D transforms.",
                    "Try a different browser (Chrome/Edge) and disable reduced-motion settings.",
                    "Click a result card to update the 3D label and the front image texture.",
                ],
                answers_ar=[
                    "الثري دي هنا عبارة عن CSS 3D cube بتقدر تلفه بالسحب بالماوس.",
                    "إذا شكله مسطّح تأكد CSS شغال والمتصفح بدعم 3D transforms.",
                    "جرّب Chrome/Edge وأوقف إعدادات تقليل الحركة.",
                    "اكبس على نتيجة عشان يتحدث اللابل والصورة الأمامية.",
                ]
            ),
            FAQItem("wrong_recommendations", _rx(r"wrong|not\s*logical|nokia|كبسات|غير\s*منطقي|توصيات\s*غلط"),
                answers_en=[
                    "If recommendations look illogical, the dataset columns might be noisy or mis-parsed.",
                    "We can improve cleaning rules (e.g., mapping 5G field, fixing RAM parsing).",
                    "Tell me an example phone that looks wrong and I’ll trace which fields caused it.",
                    "Another option: add hard filters before scoring (e.g., exclude old release years).",
                ],
                answers_ar=[
                    "لو التوصيات غير منطقية، غالباً الداتا سيت فيها قيم ملخبطة أو parsing غلط.",
                    "بنقدر نحسن التنظيف (مثل 5G field أو رام parsing).",
                    "اعطني مثال على تلفون غلط وبشرحلك أي عمود سبب المشكلة.",
                    "كمان ممكن نضيف فلاتر صارمة قبل السكور (مثل منع السنوات القديمة).",
                ]
            ),
            FAQItem("slow", _rx(r"slow|lag|بطء|بيعلق"),
                answers_en=[
                    "If it feels slow, reduce top_n or cache the cleaned dataset so it loads once.",
                    "Large CSV parsing can be optimized by saving a processed version.",
                    "For production, move scoring to a background worker or precompute features.",
                    "Tell me your CSV size and I’ll suggest the best optimization.",
                ],
                answers_ar=[
                    "إذا في بطء، قلل top_n أو استخدم كاش للداتا بعد تنظيفها مرة واحدة.",
                    "CSV الكبير يحتاج تحسين: خزّن نسخة processed.",
                    "بالإنتاج ممكن نحول السكور لخدمة أو نحسب الميزات مسبقاً.",
                    "احكيلي حجم CSV وبقترح أفضل تحسين.",
                ]
            ),
        ],
    ),
]

def tables_overview(lang: str = "en") -> str:
    # Build a human-readable "list of tables"
    lines: List[str] = []
    if lang == "ar":
        lines.append("📚 **قائمة الجداول (Knowledge Base Tables)**")
        lines.append("اكتب رقم السؤال أو انسخ السؤال كما هو:")
    else:
        lines.append("📚 **Knowledge Base Tables (FAQ)**")
        lines.append("Type a question (or copy an example):")

    n = 1
    for cat in CATEGORIES:
        title = cat.title_ar if lang == "ar" else cat.title_en
        lines.append("")
        lines.append(f"[{title}]")
        for item in cat.items:
            # show first pattern as example text
            ex = item.patterns[0]
            ex_show = ex
            # simplify regex to readable hint
            ex_show = re.sub(r"\\b", "", ex_show)
            ex_show = re.sub(r"\^|\$|\(|\)|\[|\]|\?|\*|\+|\|", " ", ex_show)
            ex_show = " ".join(ex_show.split())[:70]
            if lang == "ar":
                lines.append(f"{n}. مثال: {ex_show}")
            else:
                lines.append(f"{n}. Example: {ex_show}")
            n += 1
    return "\n".join(lines).strip()

def match_faq(message: str) -> Optional[str]:
    msg = (message or "").strip()
    if not msg:
        return None
    lang = detect_lang(msg)

    # "tables/list/help" triggers overview
    if re.search(r"\b(tables|table|help|faq|commands)\b", msg, re.I) or re.search(r"\b(قائمة|جداول|مساعدة|اسئلة|أوامر)\b", msg):
        return tables_overview(lang)

    for cat in CATEGORIES:
        for item in cat.items:
            for pat in item.patterns:
                if re.search(pat, msg, re.I):
                    answers = item.answers_ar if lang == "ar" else item.answers_en
                    return _pick(answers, msg)

    return None
