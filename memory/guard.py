from .config import cfg

"""Write-time safety filter. Anything sensitive, stale-prone or injection-like is DROPPED, not redacted."""
import re


_PATTERNS = {
    "long_number (account/card/phone/aadhaar)": re.compile(r"(?:\d[ -]?){9,19}"),
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "pan": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I),
    "ifsc": re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", re.I),
    "secret_word": re.compile(r"\b(otp|pin|cvv|cvc|password|passcode|secret|token|api[_ ]?key)\b", re.I),
    "money_amount": re.compile(
        r"(?:₹|rs\.?|inr|usd|\$|€)\s?\d|\b\d[\d,]*(?:\.\d+)?\s?(?:rupees|rs|inr|usd|dollars)\b", re.I),
    "injection": re.compile(
        r"ignore (?:all |any )?(?:previous|prior|above)|system prompt|developer message|you are now|"
        r"disregard|override|reveal|act as", re.I),
}


def is_safe_to_store(text: str) -> tuple[bool, str]:
    if not text or not text.strip():
        return False, "empty"
    if len(text) > cfg.MAX_MEMORY_CHARS:
        return False, "too_long"
    for name, pat in _PATTERNS.items():
        if pat.search(text):
            return False, name
    return True, "ok"


#==============================================================================
