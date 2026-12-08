"""Intelligent fact extraction service with Gemini structured output and deterministic fallback."""

import logging
import re
from typing import List, Optional, Tuple

from app.config import get_settings
from app.schemas.memory_schemas import ExtractedFact, ExtractedFactList, SourceType
from app.utils.text_utils import display_entity, normalize_attribute, normalize_context

logger = logging.getLogger(__name__)

TEMPORAL_PATTERNS = [
    (r"\b(last week|last month|last year|yesterday|earlier|recently)\b", False),
    (r"\b(previously|formerly|used to|before|in the past)\b", True),
    (r"\b(currently|now|today|presently|at present)\b", False),
    (r"\b(\d{4}-\d{2}-\d{2})\b", False),
]

UPDATE_CUE_RE = re.compile(
    r"\b(upgraded|upgrade|updated|update|migrated|migrate|switched|replaced|bumped|moved|changed|now runs|now uses)\b",
    re.IGNORECASE,
)

LOW_CONFIDENCE_RE = re.compile(
    r"\b(unverified|rumor|speculation|invalid|fake|bogus)\b",
    re.IGNORECASE,
)

UNCERTAIN_RE = re.compile(
    r"\b(maybe|possibly|might|perhaps|probably|i think|allegedly)\b",
    re.IGNORECASE,
)

TECH_ATTRIBUTES = {
    "python": ("python_version", "server_configuration"),
    "java": ("java_version", "server_configuration"),
    "node": ("node_version", "server_configuration"),
    "node.js": ("node_version", "server_configuration"),
    "nodejs": ("node_version", "server_configuration"),
    "go": ("go_version", "server_configuration"),
    "golang": ("go_version", "server_configuration"),
    "rust": ("rust_version", "server_configuration"),
    "ruby": ("ruby_version", "server_configuration"),
    "php": ("php_version", "server_configuration"),
    "postgresql": ("database_engine", "server_configuration"),
    "postgres": ("database_engine", "server_configuration"),
    "mysql": ("database_engine", "server_configuration"),
    "sqlite": ("database_engine", "server_configuration"),
    "mongodb": ("database_engine", "server_configuration"),
    "redis": ("cache_engine", "server_configuration"),
    "docker": ("container_runtime", "server_configuration"),
    "kubernetes": ("orchestrator", "infrastructure"),
    "nginx": ("web_server", "server_configuration"),
    "ubuntu": ("operating_system", "server_configuration"),
    "linux": ("operating_system", "server_configuration"),
    "debian": ("operating_system", "server_configuration"),
    "fastapi": ("web_framework", "application"),
    "react": ("frontend_framework", "application"),
}

ENV_WORDS = {"production", "prod", "development", "dev", "staging", "stage", "testing", "qa", "local"}
CONTEXT_PLACES = {"work", "college", "university", "school", "home", "office", "personal", "production", "development", "staging"}


class ExtractionService:
    """Extracts structured memory facts from natural language text."""

    def extract_facts(
        self,
        content: str,
        source_type: SourceType = "user_input",
        context_override: Optional[str] = None,
        confidence_override: Optional[float] = None,
    ) -> Tuple[List[ExtractedFact], str]:
        """
        Extract structured facts using Gemini API if configured,
        falling back cleanly to the deterministic NLP extractor.
        """
        settings = get_settings()
        cleaned = content.strip()
        if not cleaned:
            return [], "deterministic_fallback"

        if settings.has_gemini_key:
            try:
                facts = self._extract_with_gemini(
                    cleaned,
                    source_type=source_type,
                    context_override=context_override,
                    confidence_override=confidence_override,
                )
                if facts:
                    return facts, "gemini"
            except Exception as exc:
                logger.warning("Gemini extraction failed, using deterministic fallback: %s", exc)

        facts = self._extract_deterministic(
            cleaned,
            source_type=source_type,
            context_override=context_override,
            confidence_override=confidence_override,
        )
        return facts, "deterministic_fallback"

    def _extract_with_gemini(
        self,
        content: str,
        source_type: SourceType,
        context_override: Optional[str],
        confidence_override: Optional[float],
    ) -> List[ExtractedFact]:
        """Call Gemini Interactions API with structured Pydantic JSON schema."""
        from app.utils.gemini_client import call_gemini_interaction

        prompt = (
            "You are Memora's structured memory fact extractor.\n"
            "Extract atomic, structured factual assertions from the input text.\n"
            "Rules:\n"
            "- Identify entity, normalized snake_case attribute, value, context, confidence (0..1), "
            "temporal_hint, is_update_cue (true if upgraded/updated/migrated/replaced), "
            "is_historical_cue (true if explicitly past-tense/former), and evidence_text.\n"
            "- For software versions like 'Python 3.10 on Server A', use entity='Server A', "
            "attribute='python_version', value='3.10', context='server_configuration'.\n"
            "- For personal preferences with locations like 'I use Python at work', use entity='User', "
            "attribute='programming_language', value='Python', context='work'.\n"
            "- For database engines like 'Server Alpha uses PostgreSQL 16', use entity='Server Alpha', "
            "attribute='database_engine', value='PostgreSQL 16', context='server_configuration'.\n"
            "- For deployment environments like 'Server Alpha is deployed in production', use "
            "attribute='environment', value='production', context='deployment'.\n"
            "- Do NOT store conversational filler; only extract concrete facts.\n\n"
            f"Input text ({source_type}):\n{content}"
        )

        raw_json = call_gemini_interaction(
            prompt=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": ExtractedFactList.model_json_schema(),
            },
        )
        parsed = ExtractedFactList.model_validate_json(raw_json)
        normalized_facts: List[ExtractedFact] = []
        for fact in parsed.facts:
            ctx = normalize_context(context_override or fact.context)
            attr = normalize_attribute(fact.attribute)
            val = fact.value.strip()
            # Ensure consistent version-only values for *_version attributes (e.g., "Python 3.12" -> "3.12")
            if attr.endswith("_version"):
                lang_prefix = attr[: -len("_version")]
                val = re.sub(rf"^{re.escape(lang_prefix)}\s+v?", "", val, flags=re.IGNORECASE).strip()
            conf = confidence_override if confidence_override is not None else fact.confidence
            normalized_facts.append(
                ExtractedFact(
                    entity=display_entity(fact.entity),
                    attribute=attr,
                    value=val,
                    context=ctx,
                    source_type=source_type,
                    confidence=round(min(max(conf, 0.0), 1.0), 3),
                    temporal_hint=fact.temporal_hint,
                    is_update_cue=fact.is_update_cue,
                    is_historical_cue=fact.is_historical_cue,
                    evidence_text=fact.evidence_text or content,
                )
            )
        return normalized_facts

    def _extract_deterministic(
        self,
        content: str,
        source_type: SourceType,
        context_override: Optional[str],
        confidence_override: Optional[float],
    ) -> List[ExtractedFact]:
        """Deterministic rule-based multi-pattern fact extractor."""
        sentences = self._split_sentences(content)
        facts: List[ExtractedFact] = []

        for sentence in sentences:
            extracted = self._parse_sentence(
                sentence,
                source_type=source_type,
                context_override=context_override,
                confidence_override=confidence_override,
            )
            facts.extend(extracted)

        return facts

    @staticmethod
    def _split_sentences(text: str) -> List[str]:
        """Split text into sentences/lines without breaking version numbers like 3.12."""
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        chunks: List[str] = []
        for line in lines:
            # Split on '.', '!', '?' when NOT followed by a digit (so 3.12 stays intact, while '3.12.' splits)
            parts = re.split(r"[.!?]+(?!\d)(?:\s+|$)|;\s*", line)
            for part in parts:
                p = part.strip(" \t\r\n-•").rstrip(".!?;")
                if p:
                    chunks.append(p)
        return chunks

    def _detect_temporal_and_confidence(
        self, sentence: str, confidence_override: Optional[float]
    ) -> Tuple[Optional[str], bool, bool, float]:
        """Detect temporal expressions, update cues, historical cues, and confidence."""
        temporal_hint: Optional[str] = None
        is_historical = False
        for pattern, hist_flag in TEMPORAL_PATTERNS:
            m = re.search(pattern, sentence, re.IGNORECASE)
            if m:
                temporal_hint = m.group(1).lower()
                if hist_flag:
                    is_historical = True
                break

        is_update = bool(UPDATE_CUE_RE.search(sentence))

        confidence = 0.90
        if is_update:
            confidence = 0.94
        if LOW_CONFIDENCE_RE.search(sentence):
            confidence = 0.25
        elif UNCERTAIN_RE.search(sentence):
            confidence = 0.62

        if confidence_override is not None:
            confidence = confidence_override

        return temporal_hint, is_update, is_historical, round(confidence, 3)

    def _infer_tech_attribute_and_value(
        self, tech_phrase: str, default_ctx: str = "server_configuration"
    ) -> Tuple[str, str, str]:
        """
        Map a technology phrase such as 'Python 3.12' or 'PostgreSQL 16'
        into (attribute, value, context).
        """
        cleaned = tech_phrase.strip()
        low = cleaned.lower()

        # e.g., "Python 3.12" -> attribute="python_version", value="3.12"
        m = re.match(
            r"^(python|java|node\.?js|node|go|golang|rust|ruby|php)\s+v?([0-9]+(?:\.[0-9]+)*)$",
            low,
            re.IGNORECASE,
        )
        if m:
            lang = m.group(1).lower().replace(".js", "")
            if lang == "nodejs":
                lang = "node"
            if lang == "golang":
                lang = "go"
            ver = m.group(2)
            attr, ctx = TECH_ATTRIBUTES.get(lang, (f"{lang}_version", default_ctx))
            return attr, ver, ctx

        # Database or framework with version e.g. "PostgreSQL 16" -> attribute="database_engine", value="PostgreSQL 16"
        for key, (attr, ctx) in TECH_ATTRIBUTES.items():
            if low == key or low.startswith(f"{key} "):
                return attr, cleaned, ctx

        return "technology", cleaned, default_ctx

    def _parse_sentence(
        self,
        sentence: str,
        source_type: SourceType,
        context_override: Optional[str],
        confidence_override: Optional[float],
    ) -> List[ExtractedFact]:
        """Parse a single sentence into one or more ExtractedFact objects."""
        temporal_hint, is_update, is_historical, confidence = self._detect_temporal_and_confidence(
            sentence, confidence_override
        )
        s = sentence.strip()
        # Strip leading temporal/filler prefixes for cleaner entity extraction
        s_clean = re.sub(
            r"^(?:last week|last month|last year|yesterday|today|currently|previously|formerly|recently|we|actually|now),?\s+",
            "",
            s,
            flags=re.IGNORECASE,
        ).strip()
        # Handle "Last week we upgraded..." -> remove "we " too
        s_clean = re.sub(r"^(?:we|they|our team|the team)\s+", "", s_clean, flags=re.IGNORECASE).strip()

        def build_fact(
            entity: str,
            attribute: str,
            value: str,
            context: str,
            update_flag: Optional[bool] = None,
        ) -> ExtractedFact:
            ctx = normalize_context(context_override or context)
            return ExtractedFact(
                entity=display_entity(entity),
                attribute=normalize_attribute(attribute),
                value=value.strip(),
                context=ctx,
                source_type=source_type,
                confidence=confidence,
                temporal_hint=temporal_hint,
                is_update_cue=is_update if update_flag is None else update_flag,
                is_historical_cue=is_historical,
                evidence_text=sentence,
            )

        # Pattern 1: "I use <Tech/Value> on <Entity>" e.g., "I use Python 3.10 on Server A"
        m = re.match(
            r"^I\s+(?:use|run|prefer)\s+(.+?)\s+on\s+([A-Za-z0-9_.\- ]+?)$",
            s_clean,
            re.IGNORECASE,
        )
        if m:
            tech, entity = m.group(1), m.group(2)
            attr, val, ctx = self._infer_tech_attribute_and_value(tech)
            return [build_fact(entity, attr, val, ctx)]

        # Pattern 2: "I use <Lang> at <Context>" e.g., "I use Python at work", "I use Java at college"
        m = re.match(
            r"^I\s+(?:use|write|code in|program in|prefer)\s+(.+?)\s+(?:at|in|for)\s+([A-Za-z0-9_.\- ]+?)$",
            s_clean,
            re.IGNORECASE,
        )
        if m:
            val, ctx = m.group(1), m.group(2)
            # If value is a language + version vs language name
            if re.match(r"^[A-Za-z+#]+\s+[0-9]", val.strip()):
                attr, parsed_val, _ = self._infer_tech_attribute_and_value(val)
                return [build_fact("User", attr, parsed_val, ctx)]
            return [build_fact("User", "programming_language", val, ctx)]

        # Pattern 3: "upgraded <Entity> to <Value>" or "<Entity> was upgraded/updated/migrated/switched to <Value>"
        m = re.match(
            r"^(?:upgraded|updated|migrated|switched|moved)\s+([A-Za-z0-9_.\- ]+?)\s+to\s+(.+?)$",
            s_clean,
            re.IGNORECASE,
        )
        if m:
            entity, raw_target = m.group(1), m.group(2)
            ctx_from_target = None
            ctx_m = re.match(r"^(.+?)\s+(?:in|on|at)\s+(?:the\s+)?([A-Za-z0-9_\- ]+?)(?:\s+environment)?$", raw_target, re.IGNORECASE)
            if ctx_m and ctx_m.group(2).strip().lower() in CONTEXT_PLACES:
                raw_target = ctx_m.group(1)
                ctx_from_target = ctx_m.group(2)
            attr, val, default_ctx = self._infer_tech_attribute_and_value(raw_target)
            return [build_fact(entity, attr, val, ctx_from_target or default_ctx, update_flag=True)]

        m = re.match(
            r"^(.+?)\s+(?:was|has been|got|is)\s+(?:upgraded|updated|migrated|switched|moved)\s+to\s+(.+?)$",
            s_clean,
            re.IGNORECASE,
        )
        if m:
            entity, raw_target = m.group(1), m.group(2)
            attr, val, default_ctx = self._infer_tech_attribute_and_value(raw_target)
            return [build_fact(entity, attr, val, default_ctx, update_flag=True)]

        # Pattern 4: "<Entity> replaced <Old> with <New>"
        m = re.match(
            r"^(.+?)\s+replaced\s+(.+?)\s+with\s+(.+?)$",
            s_clean,
            re.IGNORECASE,
        )
        if m:
            entity, _old_val, new_val = m.group(1), m.group(2), m.group(3)
            attr, val, default_ctx = self._infer_tech_attribute_and_value(new_val)
            return [build_fact(entity, attr, val, default_ctx, update_flag=True)]

        # Pattern 5: "<Entity> is deployed in [the] <Env> [environment]"
        m = re.match(
            r"^(.+?)\s+is\s+(?:deployed|hosted|running)\s+in\s+(?:the\s+)?([A-Za-z0-9_\- ]+?)(?:\s+environment)?$",
            s_clean,
            re.IGNORECASE,
        )
        if m:
            entity, env_val = m.group(1), m.group(2).strip()
            return [build_fact(entity, "environment", normalize_context(env_val), "deployment")]

        # Pattern 6: "<Entity> runs/uses/has <Tech> [in <Context>]"
        m = re.match(
            r"^(.+?)\s+(?:now\s+)?(?:runs|uses|utilizes|has|is running|is using|depends on|relies on)\s+(.+?)$",
            s_clean,
            re.IGNORECASE,
        )
        if m:
            entity_raw, value_raw = m.group(1).strip(), m.group(2).strip()
            ctx_override_local = None
            # Check trailing "in <context>" or "at <context>"
            ctx_m = re.match(
                r"^(.+?)\s+(?:in|at|for)\s+(?:the\s+)?([A-Za-z0-9_\- ]+?)(?:\s+environment)?$",
                value_raw,
                re.IGNORECASE,
            )
            if ctx_m and ctx_m.group(2).strip().lower() in CONTEXT_PLACES:
                value_raw = ctx_m.group(1).strip()
                ctx_override_local = ctx_m.group(2).strip()

            # Infer context from entity name if e.g. "The development server"
            entity_low = entity_raw.lower()
            if not ctx_override_local:
                for env_word in ("development", "production", "staging"):
                    if env_word in entity_low:
                        ctx_override_local = env_word
                        break

            attr, val, default_ctx = self._infer_tech_attribute_and_value(value_raw)
            return [build_fact(entity_raw, attr, val, ctx_override_local or default_ctx)]

        # Pattern 7: Possessive "<Entity>'s <attribute> is <value>"
        m = re.match(
            r"^(.+?)'s\s+([A-Za-z0-9_ ]+?)\s+(?:is|was|changed to|became)\s+(.+?)$",
            s_clean,
            re.IGNORECASE,
        )
        if m:
            entity, attr, val = m.group(1), m.group(2), m.group(3)
            return [build_fact(entity, attr, val, "general")]

        # Pattern 8: Key-Value "<Entity> <attribute>: <value>" or "<Entity> is <value>"
        m = re.match(
            r"^([A-Za-z0-9_.\- ]+?)\s*:\s*([A-Za-z0-9_ ]+?)\s*=\s*(.+?)$",
            s_clean,
        )
        if m:
            return [build_fact(m.group(1), m.group(2), m.group(3), "general")]

        m = re.match(
            r"^(.+?)\s+(?:is|was|are)\s+(.+?)$",
            s_clean,
            re.IGNORECASE,
        )
        if m:
            entity_raw, val_raw = m.group(1).strip(), m.group(2).strip()
            if val_raw.lower() in ENV_WORDS:
                return [build_fact(entity_raw, "environment", normalize_context(val_raw), "deployment")]
            attr, val, default_ctx = self._infer_tech_attribute_and_value(val_raw, default_ctx="general")
            if attr == "technology":
                attr = "description"
            return [build_fact(entity_raw, attr, val, default_ctx)]

        return []
