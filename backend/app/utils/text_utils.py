"""Normalization, canonicalization, and linguistic helpers for Memora."""

import re
from typing import Optional


ATTRIBUTE_ALIASES = {
    "python": "python_version",
    "python_ver": "python_version",
    "python_runtime": "python_version",
    "java": "java_version",
    "java_ver": "java_version",
    "node": "node_version",
    "nodejs": "node_version",
    "postgres": "database_engine",
    "postgresql": "database_engine",
    "database": "database_engine",
    "db": "database_engine",
    "db_engine": "database_engine",
    "programming_language": "programming_language",
    "language": "programming_language",
    "primary_language": "programming_language",
    "runtime": "runtime",
    "env": "environment",
    "deployment_environment": "environment",
    "environment": "environment",
    "os": "operating_system",
    "operating_system": "operating_system",
    "framework": "framework",
    "region": "region",
    "owner": "owner",
    "port": "port",
    "status": "service_status",
}

CONTEXT_ALIASES = {
    "prod": "production",
    "production_environment": "production",
    "production": "production",
    "dev": "development",
    "development_environment": "development",
    "development": "development",
    "staging": "staging",
    "stage": "staging",
    "work": "work",
    "office": "work",
    "job": "work",
    "college": "college",
    "university": "college",
    "school": "college",
    "home": "home",
    "personal": "personal",
    "server_configuration": "server_configuration",
    "server_config": "server_configuration",
    "infrastructure": "infrastructure",
    "general": "general",
}

LANGUAGE_VALUES = {
    "python", "java", "javascript", "typescript", "go", "golang", "rust",
    "c++", "c#", "ruby", "php", "kotlin", "swift", "scala", "r",
}


def normalize_entity(entity: str) -> str:
    """Normalize an entity name for matching while preserving readable casing externally."""
    cleaned = re.sub(r"\s+", " ", entity.strip())
    # Canonicalize "the development server" / "development server" -> "development server"
    cleaned = re.sub(r"^(the|a|an)\s+", "", cleaned, flags=re.IGNORECASE)
    return cleaned.lower()


def display_entity(entity: str) -> str:
    """Clean entity string for display."""
    cleaned = re.sub(r"\s+", " ", entity.strip())
    cleaned = re.sub(r"^(the)\s+", "", cleaned, flags=re.IGNORECASE)
    if cleaned.islower():
        return " ".join(w.capitalize() for w in cleaned.split(" "))
    return cleaned


def normalize_attribute(attribute: str) -> str:
    """Normalize attribute name to canonical snake_case."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", attribute.strip().lower()).strip("_")
    return ATTRIBUTE_ALIASES.get(slug, slug or "fact")


def normalize_context(context: Optional[str]) -> str:
    """Normalize context string to canonical lowercase snake_case."""
    if not context or not context.strip():
        return "general"
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", context.strip().lower()).strip("_")
    return CONTEXT_ALIASES.get(slug, slug or "general")


def normalize_value(value: str) -> str:
    """Normalize value for comparison."""
    cleaned = re.sub(r"\s+", " ", value.strip())
    return cleaned.lower()


def extract_language_family(value: str) -> Optional[str]:
    """If value represents a language + version (e.g. 'Python 3.12' or 'Java 21'), return language family."""
    low = value.strip().lower()
    for lang in LANGUAGE_VALUES:
        if low == lang or low.startswith(f"{lang} "):
            return lang
    return None


def attributes_are_compatible_conflict(attr1: str, val1: str, attr2: str, val2: str) -> bool:
    """
    Determine whether two attributes refer to the same underlying dimension
    (e.g., `python_version` vs `java_version` when comparing `Server A uses Python 3.12`
    and `Server A uses Java 21` if extracted under `programming_language` or `runtime`).
    """
    n1 = normalize_attribute(attr1)
    n2 = normalize_attribute(attr2)
    if n1 == n2:
        return True
    # Note: Server Alpha uses Python 3.12 AND PostgreSQL 16 -> NOT conflicting (different attribute: python_version vs database_engine).
    # Only programming_language / runtime / primary_language overlap with each other.
    runtime_attrs = {"programming_language", "runtime", "primary_language"}
    if n1 in runtime_attrs and n2 in runtime_attrs:
        return True
    return False
