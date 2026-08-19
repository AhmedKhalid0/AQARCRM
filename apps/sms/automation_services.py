import logging
from datetime import timedelta
from django.utils import timezone
from .models import SMSAutomationRule, SMSAutomationExecutionLog, SMSGatewayConfig
from .services import SMSService, SMSTemplateRenderer, PhoneNormalizer
from apps.settings_app.models import SystemSettings

logger = logging.getLogger(__name__)


class SMSAutomationService:
    """محرك تنفيذ الرسائل المؤتمتة وقواعد الإرسال التلقائي"""

    @classmethod
    def get_company_name(cls) -> str:
        try:
            settings_obj = SystemSettings.get_settings()
            return settings_obj.company_name or "شركة عقار"
        except Exception:
            return "شركة عقار"

    @classmethod
    def run_due_installments_reminders(cls, target_date=None) -> dict:
        """فحص الأقساط المستحقة بعد N أيام وإرسال التذكيرات التلقائية"""
        from apps.payments.models import Installment

        rule = SMSAutomationRule.objects.filter(trigger_type='installment_reminder', is_active=True).first()
        if not rule:
            return {'status': 'skipped', 'reason': 'Rule disabled or not found', 'sent': 0}

        today = timezone.now().date()
        target_date = target_date or (today + timedelta(days=rule.days_offset))
        company_name = cls.get_company_name()

        installments = Installment.objects.filter(
            status__in=['pending', 'partial'],
            due_date=target_date
        ).select_related('invoice__lead', 'invoice__unit__project')

        sent_count = 0
        for inst in installments:
            lead = inst.invoice.lead
            if not lead or not lead.phone:
                continue

            identifier = f"inst_{inst.id}_due_{target_date.strftime('%Y%m%d')}"
            if SMSAutomationExecutionLog.objects.filter(rule=rule, target_identifier=identifier).exists():
                continue

            unit = inst.invoice.unit
            project_name = unit.project.name if unit and unit.project else "المشروع"
            unit_number = unit.unit_number if unit else "-"

            context = {
                'full_name': lead.full_name,
                'amount': f"{int(inst.amount):,}",
                'due_date': inst.due_date.strftime('%Y/%m/%d'),
                'unit_number': unit_number,
                'project_name': project_name,
                'company_name': company_name,
                'installment_label': inst.label,
                'assigned_agent': lead.assigned_to.get_full_name() if lead.assigned_to else "المستشار العقاري"
            }

            msg_text = SMSTemplateRenderer.render(rule.message_template, context)
            success, log = SMSService.send_single_sms(
                phone=lead.phone,
                message_text=msg_text,
                lead=lead,
                sender_id=rule.sender_id or None
            )

            if success:
                SMSAutomationExecutionLog.objects.create(
                    rule=rule,
                    target_identifier=identifier,
                    recipient_phone=log.recipient_phone,
                    lead=lead,
                    status='sent'
                )
                sent_count += 1

        rule.total_sent += sent_count
        rule.last_run_at = timezone.now()
        rule.save(update_fields=['total_sent', 'last_run_at'])

        return {'status': 'success', 'sent': sent_count, 'target_date': str(target_date)}

    @classmethod
    def run_overdue_installments_alerts(cls, target_date=None) -> dict:
        """فحص الأقساط المتأخرة وإرسال التنبيهات التلقائية"""
        from apps.payments.models import Installment

        rule = SMSAutomationRule.objects.filter(trigger_type='installment_overdue', is_active=True).first()
        if not rule:
            return {'status': 'skipped', 'reason': 'Rule disabled or not found', 'sent': 0}

        today = timezone.now().date()
        target_date = target_date or (today - timedelta(days=rule.days_offset))
        company_name = cls.get_company_name()

        installments = Installment.objects.filter(
            status__in=['pending', 'partial', 'overdue'],
            due_date=target_date
        ).select_related('invoice__lead', 'invoice__unit__project')

        sent_count = 0
        for inst in installments:
            lead = inst.invoice.lead
            if not lead or not lead.phone:
                continue

            identifier = f"inst_{inst.id}_overdue_{target_date.strftime('%Y%m%d')}"
            if SMSAutomationExecutionLog.objects.filter(rule=rule, target_identifier=identifier).exists():
                continue

            unit = inst.invoice.unit
            project_name = unit.project.name if unit and unit.project else "المشروع"
            unit_number = unit.unit_number if unit else "-"

            context = {
                'full_name': lead.full_name,
                'amount': f"{int(inst.amount):,}",
                'due_date': inst.due_date.strftime('%Y/%m/%d'),
                'unit_number': unit_number,
                'project_name': project_name,
                'company_name': company_name,
                'installment_label': inst.label,
                'assigned_agent': lead.assigned_to.get_full_name() if lead.assigned_to else "المستشار العقاري"
            }

            msg_text = SMSTemplateRenderer.render(rule.message_template, context)
            success, log = SMSService.send_single_sms(
                phone=lead.phone,
                message_text=msg_text,
                lead=lead,
                sender_id=rule.sender_id or None
            )

            if success:
                SMSAutomationExecutionLog.objects.create(
                    rule=rule,
                    target_identifier=identifier,
                    recipient_phone=log.recipient_phone,
                    lead=lead,
                    status='sent'
                )
                sent_count += 1

        rule.total_sent += sent_count
        rule.last_run_at = timezone.now()
        rule.save(update_fields=['total_sent', 'last_run_at'])

        return {'status': 'success', 'sent': sent_count, 'target_date': str(target_date)}

    @classmethod
    def trigger_contract_welcome(cls, invoice) -> bool:
        """إرسال تهنئة وترحيب فوري عند التعاقد على وحدة جديدة"""
        rule = SMSAutomationRule.objects.filter(trigger_type='contract_welcome', is_active=True).first()
        if not rule or not invoice:
            return False

        lead = invoice.lead
        if not lead or not lead.phone:
            return False

        identifier = f"contract_{invoice.id}_welcome"
        if SMSAutomationExecutionLog.objects.filter(rule=rule, target_identifier=identifier).exists():
            return False

        company_name = cls.get_company_name()
        unit = invoice.unit
        project_name = unit.project.name if unit and unit.project else "المشروع"
        unit_number = unit.unit_number if unit else "-"
        agent_name = invoice.created_by.get_full_name() if invoice.created_by else (
            lead.assigned_to.get_full_name() if lead.assigned_to else "المستشار العقاري"
        )

        context = {
            'full_name': lead.full_name,
            'invoice_number': invoice.invoice_number,
            'amount': f"{int(invoice.total_amount):,}",
            'unit_number': unit_number,
            'project_name': project_name,
            'contract_date': invoice.contract_date.strftime('%Y/%m/%d') if invoice.contract_date else "",
            'company_name': company_name,
            'assigned_agent': agent_name,
        }

        msg_text = SMSTemplateRenderer.render(rule.message_template, context)
        success, log = SMSService.send_single_sms(
            phone=lead.phone,
            message_text=msg_text,
            lead=lead,
            sender_id=rule.sender_id or None
        )

        if success:
            SMSAutomationExecutionLog.objects.create(
                rule=rule,
                target_identifier=identifier,
                recipient_phone=log.recipient_phone,
                lead=lead,
                status='sent'
            )
            rule.total_sent += 1
            rule.last_run_at = timezone.now()
            rule.save(update_fields=['total_sent', 'last_run_at'])
            return True
        return False

    @classmethod
    def trigger_payment_received(cls, installment) -> bool:
        """إرسال تأكيد وشكر فوري عند سداد قسط أو دفعة"""
        rule = SMSAutomationRule.objects.filter(trigger_type='payment_received', is_active=True).first()
        if not rule or not installment:
            return False

        invoice = installment.invoice
        lead = invoice.lead if invoice else None
        if not lead or not lead.phone:
            return False

        paid_amount_val = int(installment.paid_amount or installment.amount)
        identifier = f"inst_{installment.id}_paid_{paid_amount_val}"
        if SMSAutomationExecutionLog.objects.filter(rule=rule, target_identifier=identifier).exists():
            return False

        company_name = cls.get_company_name()
        unit = invoice.unit if invoice else None
        project_name = unit.project.name if unit and unit.project else "المشروع"
        unit_number = unit.unit_number if unit else "-"

        context = {
            'full_name': lead.full_name,
            'amount': f"{paid_amount_val:,}",
            'receipt_number': installment.receipt_number or f"REC-{installment.id}",
            'unit_number': unit_number,
            'project_name': project_name,
            'company_name': company_name,
            'installment_label': installment.label,
        }

        msg_text = SMSTemplateRenderer.render(rule.message_template, context)
        success, log = SMSService.send_single_sms(
            phone=lead.phone,
            message_text=msg_text,
            lead=lead,
            sender_id=rule.sender_id or None
        )

        if success:
            SMSAutomationExecutionLog.objects.create(
                rule=rule,
                target_identifier=identifier,
                recipient_phone=log.recipient_phone,
                lead=lead,
                status='sent'
            )
            rule.total_sent += 1
            rule.last_run_at = timezone.now()
            rule.save(update_fields=['total_sent', 'last_run_at'])
            return True
        return False

    @classmethod
    def trigger_lead_welcome(cls, lead) -> bool:
        """إرسال ترحيب فوري بالعميل الجديد عند تسجيله في النظام"""
        rule = SMSAutomationRule.objects.filter(trigger_type='lead_welcome', is_active=True).first()
        if not rule or not lead or not lead.phone:
            return False

        identifier = f"lead_{lead.id}_welcome"
        if SMSAutomationExecutionLog.objects.filter(rule=rule, target_identifier=identifier).exists():
            return False

        company_name = cls.get_company_name()
        agent_name = lead.assigned_to.get_full_name() if lead.assigned_to else "المستشار العقاري"

        context = {
            'full_name': lead.full_name,
            'phone': lead.phone,
            'company_name': company_name,
            'assigned_agent': agent_name,
        }

        msg_text = SMSTemplateRenderer.render(rule.message_template, context)
        success, log = SMSService.send_single_sms(
            phone=lead.phone,
            message_text=msg_text,
            lead=lead,
            sender_id=rule.sender_id or None
        )

        if success:
            SMSAutomationExecutionLog.objects.create(
                rule=rule,
                target_identifier=identifier,
                recipient_phone=log.recipient_phone,
                lead=lead,
                status='sent'
            )
            rule.total_sent += 1
            rule.last_run_at = timezone.now()
            rule.save(update_fields=['total_sent', 'last_run_at'])
            return True
        return False

    @classmethod
    def run_daily_automations(cls) -> dict:
        """تشغيل كافة المهام المؤتمتة اليومية المجدولة"""
        SMSAutomationRule.seed_default_rules()

        res_due = cls.run_due_installments_reminders()
        res_overdue = cls.run_overdue_installments_alerts()

        return {
            'timestamp': timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
            'due_reminders': res_due,
            'overdue_alerts': res_overdue,
            'total_sent': (res_due.get('sent', 0) + res_overdue.get('sent', 0))
        }
