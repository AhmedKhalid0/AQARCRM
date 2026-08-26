"""Tests for Token Optimization, Exponential Backoff, Short Keys & Data Sanitization."""
import pytest
import json
from unittest.mock import patch, MagicMock
from apps.ai_assistant.services.ai_engine import (
    AIAssistantEngine,
    call_gemini_api_with_retry,
    sanitize_data_payload,
)


def test_sanitize_data_payload():
    """Verify extra whitespace is stripped, nulls removed, and compact JSON produced."""
    sample = [
        {"client_name": "  عمرو   خالد  ", "phone": "01120312525", "notes": None, "empty_str": ""},
        {"client_name": "هشام النجار\n\n", "phone": "0157819958", "status": "active"}
    ]
    cleaned_json = sanitize_data_payload(sample)
    parsed = json.loads(cleaned_json)
    
    assert len(parsed) == 2
    assert parsed[0]["client_name"] == "عمرو خالد"
    assert "notes" not in parsed[0]
    assert "empty_str" not in parsed[0]
    assert parsed[1]["client_name"] == "هشام النجار"
    assert " " not in cleaned_json.split(":")[0]  # compact separators


@patch('apps.ai_assistant.services.ai_engine.requests.post')
def test_call_gemini_api_with_retry_on_429(mock_post):
    """Verify exponential backoff retry on HTTP 429."""
    # First attempt: 429, Second attempt: 200 Success
    resp_429 = MagicMock()
    resp_429.status_code = 429
    resp_429.text = "Rate limit reached"

    resp_200 = MagicMock()
    resp_200.status_code = 200
    resp_200.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": '{"n":true,"s":"SELECT 1","exp":"نجاح"}'}]}}]
    }

    mock_post.side_effect = [resp_429, resp_200]

    res = call_gemini_api_with_retry(
        payload={"contents": []},
        api_key="test_key",
        models=['gemini-3.1-flash-lite'],
        timeout=6,
        max_retries=1
    )

    assert res["success"] is True
    assert "SELECT 1" in res["text"]
    assert mock_post.call_count == 2


@pytest.mark.django_db
@patch('apps.ai_assistant.services.ai_engine.requests.post')
def test_ai_engine_short_json_keys_normalization(mock_post):
    """Verify AIAssistantEngine correctly maps short JSON keys (n, s, exp, ct)."""
    resp_200 = MagicMock()
    resp_200.status_code = 200
    resp_200.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": '{"n": true, "s": "SELECT full_name FROM leads_lead LIMIT 5", "exp": "قائمة العملاء", "ct": "bar", "cl": "full_name", "cv": "id"}'}]}}]
    }
    mock_post.return_value = resp_200

    engine = AIAssistantEngine(api_key="test_key")
    res = engine.process_user_query("اعرض لي العملاء")

    assert res["success"] is True
    assert res["sql_query"] == "SELECT full_name FROM leads_lead LIMIT 5"
    assert res["is_error"] is False


@pytest.mark.django_db
@patch('apps.ai_assistant.services.ai_engine.requests.post')
def test_ai_engine_self_healing_sql_auto_correction(mock_post):
    """Verify engine catches DB execution error and automatically heals SQL on retry."""
    # Mock Call 1 (Initial SQL with bad column name):
    resp_bad_sql = MagicMock()
    resp_bad_sql.status_code = 200
    resp_bad_sql.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": '{"n": true, "s": "SELECT non_existent_col FROM leads_lead LIMIT 1", "exp": "استعلام أولي"}'}]}}]
    }

    # Mock Call 2 (Repair SQL with correct column):
    resp_repaired_sql = MagicMock()
    resp_repaired_sql.status_code = 200
    resp_repaired_sql.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": '{"n": true, "s": "SELECT full_name FROM leads_lead LIMIT 1", "exp": "تم تصحيح اسم العمود"}'}]}}]
    }

    # Mock Call 3 (Executive human synthesis):
    resp_synthesis = MagicMock()
    resp_synthesis.status_code = 200
    resp_synthesis.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": "تم استخراج بيانات العميل بنجاح بعد التصحيح."}]}}]
    }

    mock_post.side_effect = [resp_bad_sql, resp_repaired_sql, resp_synthesis]

    engine = AIAssistantEngine(api_key="test_key")
    res = engine.process_user_query("اعرض أول عميل")

    assert res["success"] is True
    assert res["sql_query"] == "SELECT full_name FROM leads_lead LIMIT 1"
    assert res["is_error"] is False
    assert mock_post.call_count >= 2


def test_dynamic_template_formatting():
    """Verify _format_dynamic_template cleanly maps DB rows and deep links in 0ms."""
    engine = AIAssistantEngine(api_key="test_key")
    
    # 1. Single row with formatted currency and deep-links
    tpl = "البائع المسؤول عن العميل [{client_name}](/leads/{lead_id}/) هو **{seller_name}**، بقيمة **{total_amount} ج.م**."
    data = [{"client_name": "عمرو خالد", "lead_id": 23, "seller_name": "فاطمة الزهراء", "total_amount": 11974611}]
    
    res = engine._format_dynamic_template(tpl, data, "SELECT ...", "من البائع")
    assert "عمرو خالد" in res
    assert "/leads/23/" in res
    assert "فاطمة الزهراء" in res
    assert "11,974,611" in res

    # 2. Sanitizes zero ID deep-links to bold text
    tpl_zero = "العميل [{client_name}](/leads/{lead_id}/)"
    data_zero = [{"client_name": "عميل مجهول", "lead_id": 0}]
    res_zero = engine._format_dynamic_template(tpl_zero, data_zero, "SELECT ...", "سؤال")
    assert "**عميل مجهول**" in res_zero
    assert "/leads/0/" not in res_zero


def test_smart_query_caching():
    """Verify Smart Query Cache provides instant retrieval for normalized questions."""
    from apps.ai_assistant.services.cache_service import (
        set_cached_ai_response,
        get_cached_ai_response,
        normalize_cache_query,
        invalidate_ai_cache
    )
    invalidate_ai_cache()

    # Normalization check
    norm1 = normalize_cache_query("هنحصل كام في خلال الشهر القادم؟")
    norm2 = normalize_cache_query("  هنحصل كام فى خلال الشهر القادم ! ")
    assert norm1 == norm2

    # Cache set & hit
    mock_payload = {
        "success": True,
        "content": "المبلغ المتوقع تحصيله هو **3,241,804.77 ج.م**",
        "sql_query": "SELECT SUM(amount) ...",
        "execution_time_ms": 1100,
    }
    set_cached_ai_response("هنحصل كام في خلال الشهر القادم؟", mock_payload, ttl_seconds=60)

    cached_hit = get_cached_ai_response("هنحصل كام في خلال الشهر القادم")
    assert cached_hit is not None
    assert cached_hit["from_cache"] is True
    assert "3,241,804.77" in cached_hit["content"]


