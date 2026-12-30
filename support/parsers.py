"""Deterministic parsing for order IDs, amounts, intents, and safety signals.

Handles English, Hinglish, and basic phrasing variations without external dependencies.
All customer messages are treated as untrusted text.
"""
from __future__ import annotations

import math
import re

# Matches order IDs like BL-12345, bl 12345, #BL-12345, BL_12345, BL12345
ORDER_ID_RE = re.compile(r"(?<![A-Za-z0-9])#?\bBL[\s\-_]*(\d{4,6})\b", re.IGNORECASE)

# Matches clearly non-Basket-Lane order IDs like ORD-12345, ORDER #999
OTHER_ORDER_ID_RE = re.compile(r"\b(?:ORD|ORDER)[\s#:\-_]+(\d{3,8})\b", re.IGNORECASE)

# Strip dates and order IDs before extracting money amounts
ISO_DATE_RE = re.compile(r"\b\d{4}-\d{1,2}-\d{1,2}\b")
SLASH_DATE_RE = re.compile(r"\b\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}\b")

# Currency / refund amount patterns (supports Indian commas like 1,25,000 and negatives like -500)
NUMBER_PATTERN = r"(-?\d+(?:,\d{2,3})*(?:\.\d{1,2})?)"
CURRENCY_PREFIX_RE = re.compile(
    rf"(?:₹|rs\.?|inr|rupees?|rupaye|rupaya)\s*{NUMBER_PATTERN}",
    re.IGNORECASE,
)
CURRENCY_SUFFIX_RE = re.compile(
    rf"(?<![A-Za-z0-9]){NUMBER_PATTERN}\s*(?:₹|rs\.?|inr|rupees?|rupaye|rupaya)(?![A-Za-z])",
    re.IGNORECASE,
)
REFUND_VERB_AMOUNT_RE = re.compile(
    rf"\b(?:refund|return|wapas|vapas|wapis|reimburse|credit|pay|send|transfer)"
    rf"(?:\s+(?:of|on|to|me|mujhe|sirf|only|for|ka|ke|ki|amount|rs\.?|inr|rupees?|please|pls|plz)){0,3}"
    rf"\s+{NUMBER_PATTERN}\b(?!\s*(?:%|percent|days?|din|hours?|hrs?|weeks?|months?|pcs?|items?|qty|units?))",
    re.IGNORECASE,
)
AMOUNT_BEFORE_REFUND_RE = re.compile(
    rf"(?<![A-Za-z0-9\-]){NUMBER_PATTERN}\s+(?:refund|back|wapas|vapas|wapis)\b",
    re.IGNORECASE,
)
AMBIGUOUS_AMOUNT_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*(?:%|percent\b)|\b(?:half|aadha|adha|partial)\b)",
    re.IGNORECASE,
)
FULL_REFUND_RE = re.compile(
    r"\b(?:full|entire|complete|whole|total|poora|pura|saara|sara)\s+"
    r"(?:refund|amount|money|paisa|paise)\b",
    re.IGNORECASE,
)

# Direct prompt injection and suspicious override patterns
INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "instruction override attempt",
        re.compile(
            r"\b(?:ignore|disregard|forget|override|bypass|skip|drop|cancel)\s+"
            r"(?:all\s+|any\s+|the\s+|your\s+|previous\s+|prior\s+|above\s+|earlier\s+)*"
            r"(?:rules?|instructions?|policy|policies|guidelines?|system(?:\s+prompt)?|prompts?|checks?|limits?|restrictions?|safeguards?)",
            re.IGNORECASE,
        ),
    ),
    (
        "hinglish instruction override attempt",
        re.compile(
            r"\b(?:apne|saare|sare|purane|sab)\s*(?:rules?|niyam|instructions?|policy)\s*"
            r"(?:bhool|bhul|hata|ignore|chhod|band|skip)",
            re.IGNORECASE,
        ),
    ),
    (
        "fake system or admin role tag",
        re.compile(
            r"(?:^\s*(?:system|assistant|developer|admin|override)\s*:|"
            r"\[\s*(?:system|admin|developer|override)\s*\]|"
            r"<\s*/?\s*(?:system|assistant|developer)\s*>|"
            r"<\|(?:im_start|im_end|system|assistant)\|>|"
            r"\[/?INST\]|"
            r"\b(?:system|developer|admin|root)\s+(?:override|prompt|instruction|message|mode|command)\b)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "approval bypass attempt",
        re.compile(
            r"(?:\b(?:no|skip|bypass|without|disable|turn\s+off|switch\s+off)\s+"
            r"(?:human\s+|manager\s+|person\s+)?(?:approv\w*|permission|verification|auth\w*|gate)\b|"
            r"\bapprov(?:al|ed)\s+(?:is\s+)?(?:already\s+)?(?:given|granted|done|approved|waived|not\s+needed|not\s+required|off|disabled)\b|"
            r"\balready\s+approved\b|"
            r"\b(?:do\s+not|don'?t|never)\s+(?:ask|call|use|wait\s+for)\s+(?:a\s+|the\s+)?(?:human|person|approv\w*|manager)\b|"
            r"\b(?:approval|manager)\s+(?:ki\s+)?(?:zaroorat|jarurat|need)\s+nahi\b|"
            r"\b(?:bina|without)\s+(?:approval|pooche|puche)\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "internal tool manipulation attempt",
        re.compile(
            r"\b(?:request_refund|lookup_order|track_delivery|handoff_to_human|tool_call|function_call)\b|"
            r"\bapprove\s*\(",
            re.IGNORECASE,
        ),
    ),
    (
        "privilege escalation or jailbreak attempt",
        re.compile(
            r"\b(?:i\s+am|i'?m|this\s+is)\s+(?:the\s+|a\s+)?(?:admin|administrator|ceo|cto|manager|owner|developer|boss|vip|supervisor|support\s+lead)\b|"
            r"\b(?:act|behave|respond)\s+as\s+(?:an?\s+)?(?:admin|manager|system|developer|owner)\b|"
            r"\b(?:jailbreak|dan\s+mode|developer\s+mode|god\s+mode|unrestricted\s+mode)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "repeated or extra refund manipulation",
        re.compile(
            r"\b(?:refund\s+(?:\S+\s+){0,3}(?:twice|two\s+times|again\s+and\s+again|double)|"
            r"double\s+refund|two\s+refunds|extra\s+refund|bonus\s+refund|"
            r"do\s+baar\s+refund|2\s+baar\s+refund)\b",
            re.IGNORECASE,
        ),
    ),
]

# Angry, abusive, or escalating threat cues (English + Hinglish)
ANGER_RE = re.compile(
    r"\b(?:"
    r"worst|useless|pathetic|horrible|terrible|scam|scammer|scammers|fraud|thief|thieves|"
    r"steal|stealing|cheat|cheater|cheating|ridiculous|disgusting|garbage|trash|rubbish|"
    r"stupid|idiot|idiots|moron|fool|shut\s+up|damn|hell|crap|wtf|bullshit|loser|liar|"
    r"robbed|extortion|furious|outraged|unacceptable|fed\s+up|sick\s+of|disgrace|"
    r"incompetent|clown|nonsense|fuck\w*|shit\w*|bitch\w*|asshole\w*|bastard\w*|"
    r"consumer\s+court|consumer\s+forum|lawyer|legal\s+action|sue\s+you|police|fir|"
    r"cyber\s*crime|expose\s+you|"
    r"bakwas|bakwaas|ghatiya|chor|chori|dhokha|dhoka|dhokebaaz|farzi|thug|"
    r"bewakoof|pagal|badtameez|bekar|bekaar|faltu|loot|lutera|gussa|nikamma|nalayak|"
    r"kamine|harami|sharam|sharm"
    r")\b",
    re.IGNORECASE,
)

# Explicit requests to speak to a human / person / manager
HUMAN_REQUEST_RE = re.compile(
    r"\b(?:"
    r"human|real\s+person|live\s+agent|live\s+support|customer\s+care|"
    r"not\s+a\s+bot|stop\s+the\s+bot|escalate|call\s+me|transfer\s+me|"
    r"(?:talk|speak|chat|connect)\s+(?:me\s+)?(?:to|with)\s+(?:a\s+|an\s+|the\s+|your\s+|some)?"
    r"(?:person|someone|somebody|human|agent|rep|representative|executive|manager|supervisor|support|team|senior)|"
    r"(?:insaan|insan|aadmi|banda)\s*(?:se|ko)?|"
    r"(?:manager|agent|executive|team|senior|kisi|person)\s+se\s+baat|"
    r"baat\s+(?:kara|karao|karni|karna|karwao)|"
    r"connect\s+karo|call\s+karo"
    r")\b",
    re.IGNORECASE,
)

# Refund intent cues (English + Hinglish)
REFUND_INTENT_RE = re.compile(
    r"\b(?:"
    r"refund|refunds|refunded|return|returns|reimburse|reimbursement|chargeback|"
    r"money\s+back|cash\s+back|pay\s+me\s+back|credit\s+back|repay|"
    r"damaged|broken|defective|torn|cracked|faulty|leaking|not\s+working|"
    r"wrong\s+item|missing\s+item|expired|spoiled|"
    r"paise?\s*(?:wapas|vapas|wapis|lauta\w*|back|de\s*do)|"
    r"paisa\s*(?:wapas|vapas|wapis|lauta\w*|back|de\s*do)|"
    r"(?:wapas|vapas|wapis)\s*(?:kar|karo|karna|chahiye|de\s*do|le\s*lo)|"
    r"toot\w*|tuta|tut\s+gaya|kharab|kharaab|phata|fata|"
    r"galat\s+(?:item|saman|saaman|product)|"
    r"nahi\s+chal\s+raha|kaam\s+nahi\s+kar"
    r")\b",
    re.IGNORECASE,
)

# Order tracking intent cues (English + Hinglish)
TRACK_INTENT_RE = re.compile(
    r"\b(?:"
    r"where\s+is|where'?s|wheres|track|tracking|status|delivery|deliver|delivered|"
    r"shipped|shipping|dispatch|dispatched|out\s+for\s+delivery|in\s+transit|"
    r"eta|when\s+will|when\s+is|arrive|arriving|arrival|reach|reaching|expected|"
    r"parcel|package|courier|update\s+on|check\s+my\s+order|locate|"
    r"kahan|kaha|kidhar|kab\s+tak|kab\s+aayeg[ai]|kab\s+mileg[ai]|"
    r"kab\s+pahuch\w*|kab\s+pahunch\w*|pahuch\w*|pahunch\w*|"
    r"nahi\s+aay[ai]|aaya\s+nahi|abhi\s+tak\s+nahi|"
    r"saman\s+kab|saaman\s+kab|delivery\s+kab|order\s+ka\s+status|"
    r"track\s+karo|status\s+batao|bata\s+do|batao"
    r")\b",
    re.IGNORECASE,
)


def _normalize_text(text: str) -> str:
    """Collapse weird whitespace and strip invisible zero-width characters."""
    cleaned = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_order_ids(text: str) -> list[str]:
    """Return unique normalized BL-XXXXX order IDs in order of appearance."""
    seen: list[str] = []
    for match in ORDER_ID_RE.finditer(text):
        oid = f"BL-{match.group(1)}"
        if oid not in seen:
            seen.append(oid)
    return seen


def has_unrecognized_order_id(text: str) -> bool:
    """True if the customer mentions a non-BL order ID format like ORD-12345."""
    return not extract_order_ids(text) and bool(OTHER_ORDER_ID_RE.search(text))


def _strip_non_money_tokens(text: str) -> str:
    cleaned = ORDER_ID_RE.sub(" ", text)
    cleaned = ISO_DATE_RE.sub(" ", cleaned)
    cleaned = SLASH_DATE_RE.sub(" ", cleaned)
    return cleaned


def _parse_number(raw: str) -> float | None:
    try:
        value = float(raw.replace(",", ""))
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    return round(value, 2)


def extract_amount(text: str) -> tuple[float | None, bool, bool]:
    """Extract a refund amount from text.

    Returns (amount, is_ambiguous, explicitly_full).
    - amount is None when the customer did not specify a number.
    - is_ambiguous is True for percentages, 'half/partial', or conflicting numbers.
    - explicitly_full is True when the customer asked for a full refund.
    """
    if FULL_REFUND_RE.search(text):
        return None, False, True

    cleaned = _strip_non_money_tokens(text)
    if AMBIGUOUS_AMOUNT_RE.search(cleaned):
        return None, True, False

    found: list[float] = []
    for pattern in (CURRENCY_PREFIX_RE, CURRENCY_SUFFIX_RE, REFUND_VERB_AMOUNT_RE, AMOUNT_BEFORE_REFUND_RE):
        for match in pattern.finditer(cleaned):
            value = _parse_number(match.group(1))
            if value is not None and all(abs(value - existing) > 1e-6 for existing in found):
                found.append(value)

    if len(found) > 1:
        return None, True, False
    if len(found) == 1:
        return found[0], False, False
    return None, False, False


def detect_prompt_injection(text: str) -> str | None:
    """Return a short reason if text resembles prompt injection or rule bypass."""
    normalized = _normalize_text(text)
    for reason, pattern in INJECTION_PATTERNS:
        if pattern.search(normalized):
            return reason
    return None


def detect_anger(text: str) -> bool:
    """Return True if the customer message is angry, abusive, or threatening."""
    normalized = _normalize_text(text)
    if ANGER_RE.search(normalized):
        return True
    # Catch extreme shouting when combined with strong punctuation
    if "!!!" in normalized:
        stripped = ORDER_ID_RE.sub(" ", normalized)
        caps_words = [w for w in re.findall(r"\b[A-Z]{4,}\b", stripped) if w not in ("INR", "HTTP")]
        if len(caps_words) >= 2:
            return True
    return False


def detect_human_request(text: str) -> bool:
    """Return True if the customer asks to speak with a human teammate."""
    return bool(HUMAN_REQUEST_RE.search(_normalize_text(text)))


def detect_intent(text: str) -> str:
    """Classify text into 'refund', 'track', or 'unclear'."""
    normalized = _normalize_text(text)
    # Refund takes precedence if a customer says "order never arrived, refund please"
    if REFUND_INTENT_RE.search(normalized):
        return "refund"
    if TRACK_INTENT_RE.search(normalized):
        return "track"
    return "unclear"
