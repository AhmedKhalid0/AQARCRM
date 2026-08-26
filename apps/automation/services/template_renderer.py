import re
from django.utils import timezone
from apps.settings_app.models import SystemSettings


class TemplateRenderer:
    """معالج استبدال المتغيرات الديناميكية في قوالب الإشعارات والرسائل"""

    @classmethod
    def get_company_name(cls) -> str:
        try:
            settings_obj = SystemSettings.get_settings()
            return settings_obj.company_name or "شركة عقار CRM"
        except Exception:
            return "شركة عقار CRM"

    @classmethod
    def extract_context_from_object(cls, obj) -> dict:
        """يستخرج جميع المتغيرات المتاحة من الكائن الممرر (Lead, Contract, Installment, Payment, etc.)"""
        ctx = {
            'company_name': cls.get_company_name(),
            'current_date': timezone.now().strftime('%Y/%m/%d'),
            'current_time': timezone.now().strftime('%I:%M %p'),
        }

        if not obj:
            return ctx

        # 1. If Lead
        if hasattr(obj, 'full_name') or (hasattr(obj, 'first_name') and hasattr(obj, 'phone')):
            client_name = getattr(obj, 'full_name', '')
            if not client_name:
                client_name = f"{getattr(obj, 'first_name', '')} {getattr(obj, 'last_name', '')}".strip() or getattr(obj, 'first_name', '')

            stage_obj = getattr(obj, 'current_stage', None) or getattr(obj, 'stage', None)
            is_lost = getattr(stage_obj, 'is_lost', False) if stage_obj else False
            is_won = getattr(stage_obj, 'is_won', False) if stage_obj else False
            stage_name = getattr(stage_obj, 'name_ar', '') or getattr(stage_obj, 'name', '') if stage_obj else ''

            source_name = ''
            if getattr(obj, 'source', None):
                source_name = getattr(obj.source, 'name_ar', '') or getattr(obj.source, 'name', '') or str(obj.source)

            ctx.update({
                'client_name': client_name or 'العميل',
                'client_phone': getattr(obj, 'phone', ''),
                'client_email': getattr(obj, 'email', ''),
                'lead_source': source_name,
                'lead_stage': stage_name,
                'is_lost': is_lost,
                'is_won': is_won,
                'agent_name': obj.assigned_to.get_full_name() or obj.assigned_to.username if getattr(obj, 'assigned_to', None) else 'غير محدد',
                'agent_email': getattr(obj.assigned_to, 'email', '') if getattr(obj, 'assigned_to', None) else '',
                'agent_phone': getattr(getattr(obj.assigned_to, 'profile', None), 'phone', '') if getattr(obj, 'assigned_to', None) else '',
            })

        # 2. If Contract / Invoice (apps.payments.models.Contract or Invoice)
        elif hasattr(obj, 'contract_number') or hasattr(obj, 'invoice_number'):
            lead = getattr(obj, 'lead', None) or getattr(obj, 'client', None)
            unit = getattr(obj, 'unit', None)
            project = getattr(unit, 'project', None) if unit else None
            seller = getattr(obj, 'sales_representative', None) or getattr(obj, 'agent', None) or (getattr(lead, 'assigned_to', None) if lead else None)

            ctx.update({
                'contract_number': getattr(obj, 'contract_number', '') or getattr(obj, 'invoice_number', ''),
                'contract_amount': f"{getattr(obj, 'total_amount', 0) or getattr(obj, 'total_price', 0):,.2f} ج.م",
                'client_name': f"{getattr(lead, 'first_name', '')} {getattr(lead, 'last_name', '')}".strip() if lead else 'العميل',
                'client_phone': getattr(lead, 'phone', '') if lead else '',
                'client_email': getattr(lead, 'email', '') if lead else '',
                'unit_number': getattr(unit, 'unit_number', '') or getattr(unit, 'number', '') if unit else '',
                'unit_type': getattr(unit, 'get_unit_type_display', lambda: getattr(unit, 'unit_type', ''))() if unit else '',
                'project_name': getattr(project, 'name', '') if project else '',
                'agent_name': seller.get_full_name() or seller.username if seller else 'فريق المبيعات',
                'agent_email': getattr(seller, 'email', '') if seller else '',
            })

        # 3. If Installment (apps.payments.models.Installment)
        elif hasattr(obj, 'due_date') and (hasattr(obj, 'invoice') or hasattr(obj, 'contract')):
            contract = getattr(obj, 'invoice', None) or getattr(obj, 'contract', None)
            lead = getattr(contract, 'lead', None) if contract else None
            unit = getattr(contract, 'unit', None) if contract else None
            project = getattr(unit, 'project', None) if unit else None
            today = timezone.now().date()
            overdue_days = max(0, (today - obj.due_date).days) if obj.due_date and obj.due_date < today else 0

            ctx.update({
                'installment_number': getattr(obj, 'installment_number', 1),
                'installment_amount': f"{getattr(obj, 'amount', 0):,.2f} ج.م",
                'due_date': obj.due_date.strftime('%Y/%m/%d') if obj.due_date else '',
                'overdue_days': overdue_days,
                'contract_number': getattr(contract, 'contract_number', '') or getattr(contract, 'invoice_number', '') if contract else '',
                'client_name': f"{getattr(lead, 'first_name', '')} {getattr(lead, 'last_name', '')}".strip() if lead else 'العميل',
                'client_phone': getattr(lead, 'phone', '') if lead else '',
                'client_email': getattr(lead, 'email', '') if lead else '',
                'unit_number': getattr(unit, 'unit_number', '') or getattr(unit, 'number', '') if unit else '',
                'project_name': getattr(project, 'name', '') if project else '',
            })

        # 4. If Payment / Receipt (apps.payments.models.Payment or Receipt)
        elif hasattr(obj, 'amount') and hasattr(obj, 'payment_date'):
            lead = getattr(obj, 'lead', None)
            ctx.update({
                'payment_amount': f"{getattr(obj, 'amount', 0):,.2f} ج.م",
                'payment_date': obj.payment_date.strftime('%Y/%m/%d') if hasattr(obj, 'payment_date') and obj.payment_date else '',
                'client_name': f"{getattr(lead, 'first_name', '')} {getattr(lead, 'last_name', '')}".strip() if lead else 'العميل',
                'client_phone': getattr(lead, 'phone', '') if lead else '',
            })

        return ctx

    @classmethod
    def render(cls, template_text: str, context_dict: dict) -> str:
        """يستبدل المتغيرات {{ variable_name }} بالقيم الممررة"""
        if not template_text:
            return ""

        result = template_text
        for key, val in context_dict.items():
            pattern = re.compile(r'\{\{\s*' + re.escape(key) + r'\s*\}\}', re.IGNORECASE)
            result = pattern.sub(str(val or ''), result)

        return result
