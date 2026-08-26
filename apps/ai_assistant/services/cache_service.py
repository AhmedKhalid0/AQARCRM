"""Smart Query Cache Service for AQAR CRM AI Assistant.
Provides high-speed sub-30ms in-memory caching for frequent executive queries.
"""
import hashlib
import re
from typing import Dict, Any, Optional
from django.core.cache import cache


def normalize_cache_query(text: str) -> str:
    """Normalizes Arabic text for consistent deterministic cache keys."""
    if not text:
        return ""
    text = text.lower().strip()
    # Remove Arabic diacritics (Tashkeel)
    text = re.sub(r'[\u064B-\u065F\u0670]', '', text)
    # Normalize Alefs and common characters
    text = re.sub(r'[إأآا]', 'ا', text)
    text = re.sub(r'[ة]', 'ه', text)
    text = re.sub(r'[ى]', 'ي', text)
    # Remove punctuation
    text = re.sub(r'[؟\?\.,!:\-_]', '', text)
    # Unify whitespaces
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def get_query_cache_key(question: str, user_id: Optional[int] = None) -> str:
    """Generates unique deterministic MD5 cache key for normalized question."""
    norm = normalize_cache_query(question)
    raw_key = f"ai_crm_query_{norm}"
    hash_digest = hashlib.md5(raw_key.encode('utf-8')).hexdigest()
    return f"aqar_ai_q_{hash_digest}"


def get_cached_ai_response(question: str, user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Retrieves cached response dict if available (TTL not expired)."""
    cache_key = get_query_cache_key(question, user_id)
    try:
        cached_data = cache.get(cache_key)
        if cached_data and isinstance(cached_data, dict):
            cached_data["from_cache"] = True
            return cached_data
    except Exception:
        pass
    return None


def set_cached_ai_response(question: str, response_data: Dict[str, Any], ttl_seconds: int = 180, user_id: Optional[int] = None) -> None:
    """Stores query response payload in cache with default 3-minute TTL."""
    if not response_data or not response_data.get("success"):
        return
    cache_key = get_query_cache_key(question, user_id)
    try:
        # Clone to avoid mutating original
        payload_to_cache = dict(response_data)
        payload_to_cache["from_cache"] = True
        cache.set(cache_key, payload_to_cache, timeout=ttl_seconds)
    except Exception:
        pass


def invalidate_ai_cache() -> None:
    """Clears all AI cached query results."""
    try:
        cache.clear()
    except Exception:
        pass
