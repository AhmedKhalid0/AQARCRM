"""AI Quota and Token Governance Service.
Manages subscription quotas, token consumption tracking, rate limiting, and BYOK (Bring Your Own Key).
"""
import logging
from datetime import timedelta
from typing import Tuple, Dict, Any, Optional

from django.utils import timezone
from django.db.models import F
from django.core.cache import cache

from apps.settings_app.models import SystemSettings
from apps.ai_assistant.models import AITokenUsageLog

logger = logging.getLogger(__name__)


class AIQuotaService:
    """Enterprise AI Token Quota, Rate Limiter, and Usage Tracking Service."""

    @classmethod
    def get_settings(cls) -> SystemSettings:
        return SystemSettings.get_settings()

    @classmethod
    def can_execute_query(cls, user) -> Tuple[bool, str, bool]:
        """
        Validates if the user and company can execute an AI query.
        Returns:
            (allowed: bool, reason_or_error_message: str, is_custom_key: bool)
        """
        sys_settings = cls.get_settings()

        # 1. Is AI enabled globally?
        if not sys_settings.ai_assistant_enabled:
            return False, "تم تعطيل المساعد التحليلي الذكي من إعدادات النظام من قبل الإدارة.", False

        # 2. Check User Role Permissions
        if user and not user.is_superuser:
            allowed_roles = [r.strip() for r in (sys_settings.ai_allowed_roles or "").split(',') if r.strip()]
            user_roles = []
            if hasattr(user, 'profile') and user.profile:
                if getattr(user.profile, 'role', None):
                    user_roles.append(user.profile.role.code if hasattr(user.profile.role, 'code') else str(user.profile.role))
                if getattr(user.profile, 'is_manager', False):
                    user_roles.extend(['manager', 'sales_manager', 'general_manager'])
            
            # Check if user has any allowed role
            has_role = any(r in allowed_roles for r in user_roles) or 'all' in allowed_roles
            if not has_role and allowed_roles:
                return False, "ليس لديك صلاحية استخدام المساعد الذكي. تواصل مع مدير النظام.", False

        # 3. Check User Rate Limit Per Minute
        if user and sys_settings.ai_rate_limit_per_minute > 0:
            minute_cache_key = f"ai_rate_{user.id}_{timezone.now().strftime('%Y%m%d%H%M')}"
            current_minute_count = cache.get(minute_cache_key, 0)
            if current_minute_count >= sys_settings.ai_rate_limit_per_minute:
                return False, f"تجاوزت الحد المسموح للأسئلة في الدقيقة ({sys_settings.ai_rate_limit_per_minute} أسئلة/دقيقة). يرجى الانتظار بضع ثوانٍ.", False

        # 4. Check User Daily Limit
        if user and not user.is_superuser and sys_settings.ai_daily_limit_per_user > 0:
            today_str = timezone.now().strftime('%Y%m%d')
            daily_cache_key = f"ai_daily_{user.id}_{today_str}"
            current_daily_count = cache.get(daily_cache_key, 0)
            if current_daily_count >= sys_settings.ai_daily_limit_per_user:
                return False, f"تجاوزت الحد اليومي المسموح به لحسابك ({sys_settings.ai_daily_limit_per_user} سؤالاً/يوم).", False

        # 5. Check Company Monthly Token Quota
        is_custom_key = sys_settings.is_custom_ai_key_active

        if not is_custom_key and sys_settings.is_ai_quota_exceeded:
            used = sys_settings.ai_tokens_used_this_month
            total = sys_settings.total_ai_token_limit
            plan_name = sys_settings.subscription_plan.name_ar if sys_settings.subscription_plan else "الباقة الحالية"
            return (
                False,
                f"⚠️ استنفدت شركتكم كوتا توكنز الذكاء الاصطناعي للشهر الحالي ({used:,} / {total:,} توكن) ضمن {plan_name}. "
                f"يرجى ترقية الباقة أو شحن رصيد إضافي لمتابعة الاستخدام.",
                False
            )

        return True, "OK", is_custom_key

    @classmethod
    def record_usage(
        cls,
        user=None,
        session=None,
        query_preview: str = "",
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        model_used: str = "gemini-2.5-flash"
    ) -> Optional[AITokenUsageLog]:
        """
        Records the AI token consumption in both the log table and the company's monthly accumulator.
        """
        sys_settings = cls.get_settings()
        is_custom_key = sys_settings.is_custom_ai_key_active

        if total_tokens <= 0:
            total_tokens = prompt_tokens + completion_tokens

        # Fallback estimate if total_tokens is 0 (approx 1 token per 4 characters)
        if total_tokens <= 0 and query_preview:
            total_tokens = max(50, len(query_preview) // 3)

        try:
            log_entry = AITokenUsageLog.objects.create(
                user=user if user and getattr(user, 'is_authenticated', False) else None,
                session=session,
                query_preview=query_preview[:250],
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                model_used=model_used,
                is_custom_key=is_custom_key
            )
        except Exception as e:
            logger.error(f"Error creating AITokenUsageLog: {e}")
            log_entry = None

        # Update User Rate and Daily Cache
        if user and getattr(user, 'is_authenticated', False):
            now = timezone.now()
            minute_cache_key = f"ai_rate_{user.id}_{now.strftime('%Y%m%d%H%M')}"
            daily_cache_key = f"ai_daily_{user.id}_{now.strftime('%Y%m%d')}"
            
            try:
                cache.set(minute_cache_key, cache.get(minute_cache_key, 0) + 1, timeout=90)
                cache.set(daily_cache_key, cache.get(daily_cache_key, 0) + 1, timeout=86400)
            except Exception:
                pass

        # Increment Company Monthly Token Counter if not using custom key
        if not is_custom_key and total_tokens > 0:
            try:
                SystemSettings.objects.filter(pk=sys_settings.pk).update(
                    ai_tokens_used_this_month=F('ai_tokens_used_this_month') + total_tokens
                )
                cache.delete('system_settings')
            except Exception as e:
                logger.error(f"Error incrementing ai_tokens_used_this_month: {e}")

        return log_entry

    @classmethod
    def get_quota_status(cls) -> Dict[str, Any]:
        """Returns comprehensive real-time quota status and analytics for dashboards."""
        sys_settings = cls.get_settings()
        is_custom_key = sys_settings.is_custom_ai_key_active
        monthly_quota = sys_settings.ai_monthly_token_quota
        extra_balance = sys_settings.ai_extra_tokens_balance
        total_limit = sys_settings.total_ai_token_limit
        tokens_used = sys_settings.ai_tokens_used_this_month
        tokens_remaining = sys_settings.ai_tokens_remaining
        usage_percent = sys_settings.ai_quota_usage_percent
        is_exceeded = sys_settings.is_ai_quota_exceeded

        # Calculate days until next monthly reset (1st day of next month)
        now = timezone.now()
        if now.month == 12:
            next_reset = now.replace(year=now.year + 1, month=1, day=1, hour=0, minute=0, second=0)
        else:
            next_reset = now.replace(month=now.month + 1, day=1, hour=0, minute=0, second=0)
        days_until_reset = max(1, (next_reset.date() - now.date()).days)

        # Health tier indicator
        if is_custom_key:
            status_tier = "custom"
            status_color = "info"
            status_label = "مفتاح خاص غير محدود (BYOK)"
        elif is_exceeded:
            status_tier = "exceeded"
            status_color = "danger"
            status_label = "تم استنفاد الرصيد"
        elif usage_percent >= 85:
            status_tier = "warning"
            status_color = "warning"
            status_label = "رصيد منخفض (تحذير)"
        else:
            status_tier = "healthy"
            status_color = "success"
            status_label = "رصيد نشط ومتاح"

        plan = sys_settings.subscription_plan
        plan_data = {
            "name_ar": plan.name_ar if plan else "الباقة الافتراضية",
            "code": plan.code if plan else "default",
            "price": float(plan.price) if plan else 0.0,
            "max_users": plan.max_users if plan else sys_settings.items_per_page,
            "has_whatsapp": plan.has_whatsapp if plan else True,
            "has_meta_leads": plan.has_meta_leads if plan else True,
        }

        return {
            "is_custom_key": is_custom_key,
            "monthly_quota": monthly_quota,
            "extra_balance": extra_balance,
            "total_limit": total_limit,
            "tokens_used": tokens_used,
            "tokens_remaining": tokens_remaining,
            "usage_percent": usage_percent,
            "is_exceeded": is_exceeded,
            "status_tier": status_tier,
            "status_color": status_color,
            "status_label": status_label,
            "days_until_reset": days_until_reset,
            "last_reset_date": sys_settings.ai_last_reset_date,
            "plan": plan_data,
            "subscription_status": sys_settings.get_subscription_status_display() if hasattr(sys_settings, 'get_subscription_status_display') else sys_settings.subscription_status,
            "subscription_end_date": sys_settings.subscription_end_date,
        }

    @classmethod
    def add_extra_tokens(cls, amount: int) -> int:
        """Adds purchased extra tokens to the company's balance."""
        if amount <= 0:
            return 0
        sys_settings = cls.get_settings()
        SystemSettings.objects.filter(pk=sys_settings.pk).update(
            ai_extra_tokens_balance=F('ai_extra_tokens_balance') + amount
        )
        cache.delete('system_settings')
        return cls.get_settings().ai_extra_tokens_balance

    @classmethod
    def reset_monthly_quota(cls) -> bool:
        """Resets the monthly token accumulator to zero and updates reset date."""
        sys_settings = cls.get_settings()
        sys_settings.ai_tokens_used_this_month = 0
        sys_settings.ai_last_reset_date = timezone.now().date()
        sys_settings.save()
        cache.delete('system_settings')
        logger.info(f"Monthly AI token quota reset successfully for company {sys_settings.company_name}")
        return True
