"""Automatic memory extraction from user messages using structured LLM output."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from .manager import MemoryManager

ALLOWED_SEMANTIC_KEYS: frozenset[str] = frozenset(
    {
        "preferred_language",
        "response_style",
        "communication_channel",
        "timezone",
    }
)

_SENSITIVE_KEYWORD_RE = re.compile(
    r"\b("
    r"password|passwd|pwd|pin|otp|cvv|cvc|passcode|security\s*code|"
    r"one[- ]time\s*password|auth(?:entication)?\s*token|access\s*token|"
    r"refresh\s*token|api[-_ ]?key|secret[-_ ]?key|private[-_ ]?key|"
    r"bearer|jwt|ssn|social\s*security|iban|routing\s*number|sort\s*code|"
    r"account\s*number|card\s*number"
    r")\b",
    re.IGNORECASE,
)
_CARD_NUMBER_RE = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
_BANK_ACCOUNT_CONTEXT_RE = re.compile(
    r"\b(?:account|acct|card|routing|iban|swift)\s*(?:no\.?|num(?:ber)?|#|:|=)?\s*"
    r"(?=[A-Za-z0-9-]*\d)[A-Za-z0-9-]{4,24}\b",
    re.IGNORECASE,
)
_SECRET_VALUE_CONTEXT_RE = re.compile(
    r"\b(?:pin|otp|cvv|cvc|security\s*code|passcode|password|token)\s*"
    r"(?:is|:|=|#)\s*[A-Za-z0-9._-]{3,}\b",
    re.IGNORECASE,
)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")

_EXTRACTION_SYSTEM_PROMPT = (
    "You extract long-term memory for a Banking Support Agent.\n"
    "Rules:\n"
    "1. Semantic memory: ONLY extract stable user preferences for these exact keys: "
    "preferred_language, response_style, communication_channel, timezone.\n"
    "2. Episodic memory: ONLY extract significant security incidents or serious account problems, "
    "such as lost or stolen cards, suspected fraud, unauthorized transactions, or disputes (importance 1 to 5). "
    "NEVER store routine balance checks, transaction lookups, account enquiries, or requests about another customer.\n"
    "3. NEVER extract passwords, PINs, OTPs, CVVs, auth tokens, card numbers, "
    "account numbers, or any sensitive banking/authentication identifiers.\n"
    "4. Do NOT invent workflows or procedures.\n"
    "5. If nothing meaningful exists, return empty semantic and episodic lists."
)


class SemanticItem(BaseModel):
    """Structured semantic preference extracted from a user message."""

    key: str
    value: str


class EpisodicItem(BaseModel):
    """Structured episodic event extracted from a user message."""

    event: str
    importance: int = Field(default=1)


class ExtractionResult(BaseModel):
    """Structured extraction output containing semantic and episodic items."""

    semantic: list[SemanticItem] = Field(default_factory=list)
    episodic: list[EpisodicItem] = Field(default_factory=list)


def _contains_sensitive_data(text: str) -> bool:
    if not text:
        return False
    if _JWT_RE.search(text):
        return True
    if _CARD_NUMBER_RE.search(text):
        return True
    if _SECRET_VALUE_CONTEXT_RE.search(text):
        return True
    if _BANK_ACCOUNT_CONTEXT_RE.search(text):
        return True
    if _SENSITIVE_KEYWORD_RE.search(text):
        return True
    return False


class MemoryExtractor:
    """Extracts and validates semantic and episodic memories from user messages."""

    def __init__(self, manager: MemoryManager, llm) -> None:
        self.manager = manager
        self.llm = llm

    def extract(self, message: str) -> ExtractionResult:
        """Extract semantic and episodic items from a user message via structured LLM output."""
        if not isinstance(message, str) or not message.strip():
            return ExtractionResult(semantic=[], episodic=[])

        structured_llm = self.llm.with_structured_output(ExtractionResult)
        prompt = (
            f"{_EXTRACTION_SYSTEM_PROMPT}\n\n"
            f"User message:\n{message.strip()}"
        )
        raw = structured_llm.invoke(prompt)

        if isinstance(raw, ExtractionResult):
            return raw
        if isinstance(raw, dict):
            parsed = raw.get("parsed", raw)
            if isinstance(parsed, ExtractionResult):
                return parsed
            return ExtractionResult.model_validate(parsed)
        return ExtractionResult.model_validate(raw)

    def validate_extraction(self, result: ExtractionResult) -> ExtractionResult:
        """Filter extraction output against the semantic allowlist and sensitive-data rules."""
        if not isinstance(result, ExtractionResult):
            result = ExtractionResult.model_validate(result)

        valid_semantic_by_key: dict[str, SemanticItem] = {}
        for item in result.semantic:
            key = item.key.strip() if isinstance(item.key, str) else ""
            value = item.value.strip() if isinstance(item.value, str) else ""
            if not key or not value:
                continue
            if key not in ALLOWED_SEMANTIC_KEYS:
                continue
            if _contains_sensitive_data(key) or _contains_sensitive_data(value):
                continue
            valid_semantic_by_key[key] = SemanticItem(key=key, value=value)

        valid_episodic: list[EpisodicItem] = []
        significant_event_re = re.compile(
            r"\b(lost|stolen|fraud|unauthorized|unauthorised|"
            r"dispute|suspicious|compromised|blocked|identity theft|"
            r"account takeover|phishing|failed payment|payment failure|card declined|declined payment)\b",
            re.IGNORECASE,
        )
        seen_events: set[str] = set()
        for item in result.episodic:
            event = item.event.strip() if isinstance(item.event, str) else ""
            if not event:
                continue
            if _contains_sensitive_data(event):
                continue
            if not significant_event_re.search(event):
                continue
            if isinstance(item.importance, bool) or not isinstance(item.importance, int):
                continue
            importance = max(1, min(5, item.importance))
            normalized_event = event.casefold()
            if normalized_event in seen_events:
                continue
            seen_events.add(normalized_event)
            valid_episodic.append(EpisodicItem(event=event, importance=importance))

        return ExtractionResult(
            semantic=list(valid_semantic_by_key.values()),
            episodic=valid_episodic,
        )

    def process_message(
        self,
        user_id: str,
        session_id: str,
        message_id: str,
        message: str,
    ) -> dict:
        """Claim, extract, validate, and persist memories for a single user message."""
        if not self.manager.claim_extraction(user_id=user_id, session_id=session_id, message_id=message_id):
            return {
                "semantic_saved": 0,
                "episodic_saved": 0,
                "skipped_duplicate": 1,
            }

        semantic_saved = 0
        episodic_saved = 0
        try:
            raw_result = self.extract(message)
            validated = self.validate_extraction(raw_result)

            for item in validated.semantic:
                self.manager.create_semantic(
                    user_id=user_id,
                    key=item.key,
                    value=item.value,
                    source_message_id=message_id,
                )
                semantic_saved += 1

            for item in validated.episodic:
                self.manager.create_episodic(
                    user_id=user_id,
                    session_id=session_id,
                    message_id=message_id,
                    event=item.event,
                    importance=item.importance,
                )
                episodic_saved += 1

            self.manager.finish_extraction(
                user_id=user_id,
                session_id=session_id,
                message_id=message_id,
                error=None,
            )
            return {
                "semantic_saved": semantic_saved,
                "episodic_saved": episodic_saved,
                "skipped_duplicate": 0,
            }
        except Exception as exc:
            self.manager.finish_extraction(
                user_id=user_id,
                session_id=session_id,
                message_id=message_id,
                error=str(exc),
            )
            raise
