"""Rate Limiter & Quota Service for AI Assistant.
Prevents spamming, API quota exhaustion, and denial of service.
"""
from django.core.cache import cache
from django.utils.timezone import now
from typing import Tuple, Optional

from apps.settings_app.models import SystemSettings
from apps.ai_assistant.models import AIChatMessage


def check_ai_rate_limits(user) -> Tuple[bool, Optional[str]]:
    """
    Validates that the user has not exceeded the minute rate limit
    or their daily question quota.
    
    Returns:
        (is_allowed: bool, error_message: Optional[str])
    """
    # Superusers bypass rate limits
    if getattr(user, 'is_superuser', False):
        return True, None

    settings_obj = SystemSettings.get_settings()

    # 0. Check Subscription Plan Feature Flag
    if settings_obj.subscription_plan and not settings_obj.subscription_plan.has_ai_assistant:
        return False, "المساعد التحليلي الذكي غير مشمول ضمن باقة اشتراككم الحالية. يرجى الترقية لتفعيله."

    # 1. Check Global AI Master Switch
    if not settings_obj.ai_assistant_enabled:
        return False, "المساعد الذكي معطل حالياً من قِبل إدارة النظام."

    # 2. Check Role-Based Access
    user_role = getattr(user, 'role', 'agent')
    allowed_roles = [r.strip().lower() for r in (settings_obj.ai_allowed_roles or '').split(',') if r.strip()]
    if not user.is_staff and user_role.lower() not in allowed_roles:
        return False, "عذراً، حسابك الحالي غير مصرح له باستخدام المساعد التحليلي الذكي. يرجى مراجعة إدارة النظام."

    # 3. Minute Rate Limit (e.g. max 5 questions per 60 seconds)
    limit_per_minute = settings_obj.ai_rate_limit_per_minute or 5
    minute_cache_key = f"ai_rate_limit_{user.id}_{int(now().timestamp() // 60)}"
    current_minute_count = cache.get(minute_cache_key, 0)

    if current_minute_count >= limit_per_minute:
        return False, f"⚠️ لقد تجاوزت الحد الأقصى للأسئلة في الدقيقة ({limit_per_minute} أسئلة/دقيقة). يرجى الانتظار بضع ثوانٍ قبل السؤال مجدداً."

    # 4. Daily Quota Limit (e.g. max 50 questions per day)
    daily_limit = settings_obj.ai_daily_limit_per_user
    if daily_limit and daily_limit > 0:
        today_date = now().date()
        today_count = AIChatMessage.objects.filter(
            session__user=user,
            sender='user',
            created_at__date=today_date
        ).count()

        if today_count >= daily_limit:
            return False, f"⚠️ لقد استهلكت رصيدك اليومي المسموح به من الأسئلة التحليلية ({daily_limit} سؤال/يوم). سيتجدد رصيدك غداً."

    # 5. Check Company Monthly Token Quota (if not using custom key)
    if not settings_obj.is_custom_ai_key_active and settings_obj.is_ai_quota_exceeded:
        used = settings_obj.ai_tokens_used_this_month
        total = settings_obj.total_ai_token_limit
        plan_name = settings_obj.subscription_plan.name_ar if settings_obj.subscription_plan else "الباقة الحالية"
        return False, f"⚠️ استنفدت شركتكم كوتا توكنز الذكاء الاصطناعي للشهر الحالي ({used:,} / {total:,} توكن) ضمن {plan_name}. يرجى ترقية الباقة أو شحن رصيد إضافي لمتابعة الاستخدام."

    # Increment minute cache counter (expires in 70s)
    cache.set(minute_cache_key, current_minute_count + 1, timeout=70)

    return True, None
