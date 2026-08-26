import logging
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.notifications.services import create_notification
from apps.automation.models import AutomationLog

logger = logging.getLogger(__name__)
User = get_user_model()


class NotificationDispatcher:
    """الموزع المركزي لإرسال التنبيهات عبر القنوات المتعددة (إيميل، واتساب، إشعار نظام، SMS)"""

    @classmethod
    def dispatch(cls, rule, context_data: dict, target_obj=None) -> dict:
        """
        توزيع وإرسال التنبيهات لجميع المستلمين المحددين عبر القنوات المفعلة في القاعدة
        """
        from apps.automation.services.template_renderer import TemplateRenderer

        # 1. Render subject & message with variables
        rendered_subject = TemplateRenderer.render(rule.email_subject or "تنبيه من عقار CRM", context_data)
        rendered_message = TemplateRenderer.render(rule.message_template, context_data)

        # 2. Collect Recipients
        recipients = cls._resolve_recipients(rule, target_obj, context_data)
        
        email_list = recipients['emails']
        phone_list = recipients['phones']
        user_list = recipients['users']

        channels_used = []
        results_summary = []
        overall_success = True

        # ─── CHANNEL 1: Email ───
        if rule.channel_email and email_list:
            channels_used.append("إيميل")
            try:
                from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@aqarcrm.com')
                # Send email to each recipient
                send_mail(
                    subject=rendered_subject,
                    message=rendered_message,
                    from_email=from_email,
                    recipient_list=email_list,
                    fail_silently=False,
                )
                results_summary.append(f"📧 تم إرسال البريد الإلكتروني إلى ({len(email_list)}) مستلم")
            except Exception as e:
                logger.exception(f"[Automation Dispatcher] Email failed for rule {rule.id}: {e}")
                results_summary.append(f"❌ فشل البريد: {str(e)}")
                overall_success = False

        # ─── CHANNEL 2: WhatsApp ───
        if rule.channel_whatsapp and phone_list:
            channels_used.append("واتساب")
            try:
                from apps.whatsapp.services import MetaCloudApiService
                api = MetaCloudApiService()
                sent_wa_count = 0
                for phone in phone_list:
                    if phone:
                        res = api.send_text_message(phone, rendered_message)
                        if res.get('status') == 'success':
                            sent_wa_count += 1
                        else:
                            logger.warning(f"[Automation Dispatcher] WA Error for {phone}: {res.get('message')}")
                results_summary.append(f"💬 تم إرسال واتساب إلى ({sent_wa_count}/{len(phone_list)}) رقم")
            except Exception as e:
                logger.exception(f"[Automation Dispatcher] WhatsApp failed for rule {rule.id}: {e}")
                results_summary.append(f"❌ فشل واتساب: {str(e)}")
                overall_success = False

        # ─── CHANNEL 3: In-App System Notification ───
        if rule.channel_in_app and user_list:
            channels_used.append("إشعار نظام")
            try:
                link_url = cls._resolve_object_url(target_obj)
                for u in user_list:
                    create_notification(
                        user=u,
                        title=rendered_subject,
                        message=rendered_message,
                        notification_type='system',
                        link_url=link_url
                    )
                results_summary.append(f"🔔 تم بث إشعار النظام إلى ({len(user_list)}) مستخدم")
            except Exception as e:
                logger.exception(f"[Automation Dispatcher] In-App Notification failed for rule {rule.id}: {e}")
                results_summary.append(f"❌ فشل إشعار النظام: {str(e)}")
                overall_success = False

        # ─── CHANNEL 4: SMS ───
        if rule.channel_sms and phone_list:
            channels_used.append("SMS")
            try:
                from apps.sms.services import SMSService
                sent_sms_count = 0
                for phone in phone_list:
                    if phone:
                        success, sid, err = SMSService.send_single_sms(phone, rendered_message)
                        if success:
                            sent_sms_count += 1
                results_summary.append(f"📱 تم إرسال SMS إلى ({sent_sms_count}/{len(phone_list)}) رقم")
            except Exception as e:
                logger.exception(f"[Automation Dispatcher] SMS failed for rule {rule.id}: {e}")
                results_summary.append(f"❌ فشل SMS: {str(e)}")

        # 3. Create AutomationLog
        target_repr = str(target_obj) if target_obj else "تقرير دوري / مالي"
        target_id = str(getattr(target_obj, 'id', '')) if target_obj else ''
        recipients_str = f"Emails: {', '.join(email_list)} | Phones: {', '.join(phone_list)} | Users: {', '.join([u.username for u in user_list])}"

        status_val = 'success' if overall_success and channels_used else ('failed' if not overall_success and not channels_used else 'partial')
        if not channels_used:
            status_val = 'skipped'
            results_summary.append("تم التخطي لعدم توفر قنوات أو مستلمين متطابقين.")

        log_entry = AutomationLog.objects.create(
            rule=rule,
            trigger_event=rule.trigger_type,
            target_object_id=target_id,
            target_object_repr=target_repr[:250],
            channels_used=", ".join(channels_used) or "لا يوجد",
            recipients_summary=recipients_str,
            rendered_message=rendered_message,
            status=status_val,
            details="\n".join(results_summary)
        )

        # 4. Update Rule Stats
        rule.execution_count += 1
        rule.last_run_at = timezone.now()
        rule.save(update_fields=['execution_count', 'last_run_at'])

        return {
            'success': overall_success,
            'status': status_val,
            'channels': channels_used,
            'log_id': log_entry.id,
            'summary': results_summary
        }

    @classmethod
    def _resolve_recipients(cls, rule, target_obj, context_data: dict) -> dict:
        """يحدد جميع المستلمين (إيميلات، أرقام هواتف، ومستخدمين) بناءً على إعدادات القاعدة"""
        emails = set()
        phones = set()
        users = set()

        # 1. Custom Emails & Phones
        if rule.custom_emails:
            for em in rule.custom_emails.split(','):
                em_clean = em.strip()
                if em_clean and '@' in em_clean:
                    emails.add(em_clean)

        if rule.custom_phones:
            for ph in rule.custom_phones.split(','):
                ph_clean = ph.strip()
                if ph_clean:
                    phones.add(ph_clean)

        # 2. Client (Owner of Lead / Contract)
        if rule.notify_client:
            client_email = context_data.get('client_email')
            client_phone = context_data.get('client_phone')
            if client_email and '@' in client_email:
                emails.add(client_email)
            if client_phone:
                phones.add(client_phone)

        # 3. Assigned Agent
        if rule.notify_agent and target_obj:
            agent = None
            if hasattr(target_obj, 'assigned_to') and target_obj.assigned_to:
                agent = target_obj.assigned_to
            elif hasattr(target_obj, 'sales_representative') and target_obj.sales_representative:
                agent = target_obj.sales_representative
            elif hasattr(target_obj, 'invoice') and getattr(target_obj.invoice, 'sales_representative', None):
                agent = target_obj.invoice.sales_representative
            elif hasattr(target_obj, 'lead') and getattr(target_obj.lead, 'assigned_to', None):
                agent = target_obj.lead.assigned_to

            if agent:
                users.add(agent)
                if agent.email:
                    emails.add(agent.email)
                agent_phone = getattr(getattr(agent, 'profile', None), 'phone', None)
                if agent_phone:
                    phones.add(agent_phone)

        # 4. Sales Manager
        if rule.notify_manager:
            managers = User.objects.filter(is_active=True, groups__name__icontains='manager') | User.objects.filter(is_staff=True, is_active=True)
            for m in managers[:3]:
                users.add(m)
                if m.email:
                    emails.add(m.email)
                m_phone = getattr(getattr(m, 'profile', None), 'phone', None)
                if m_phone:
                    phones.add(m_phone)

        # 5. Financial Accountant
        if getattr(rule, 'notify_accountant', False):
            accountants = User.objects.filter(is_active=True, profile__role__name='accountant')
            if not accountants.exists():
                accountants = User.objects.filter(is_active=True, username__icontains='accountant')
            for acc in accountants:
                users.add(acc)
                if acc.email:
                    emails.add(acc.email)
                acc_phone = getattr(getattr(acc, 'profile', None), 'phone', None)
                if acc_phone:
                    phones.add(acc_phone)

        # 6. All Admins
        if rule.notify_admins:
            admins = User.objects.filter(is_superuser=True, is_active=True)
            for a in admins:
                users.add(a)
                if a.email:
                    emails.add(a.email)

        # 7. Specific Picked Users (مستخدمون محددون بالاسم)
        if hasattr(rule, 'specific_users'):
            for u in rule.specific_users.filter(is_active=True):
                users.add(u)
                if u.email:
                    emails.add(u.email)
                u_phone = getattr(getattr(u, 'profile', None), 'phone', None)
                if u_phone:
                    phones.add(u_phone)

        return {
            'emails': list(emails),
            'phones': list(phones),
            'users': list(users)
        }

    @classmethod
    def _resolve_object_url(cls, target_obj) -> str:
        """يحدد رابط السجل المعني داخل الـ CRM"""
        if not target_obj:
            return '/automation/'

        # Lead URL
        if hasattr(target_obj, 'first_name') and hasattr(target_obj, 'phone'):
            return f'/leads/{target_obj.id}/'
        # Contract / Invoice URL
        elif hasattr(target_obj, 'contract_number') or hasattr(target_obj, 'invoice_number'):
            return f'/contracts/{target_obj.id}/'
        # Installment URL
        elif hasattr(target_obj, 'invoice') and target_obj.invoice:
            return f'/contracts/{target_obj.invoice.id}/'
        
        return '/automation/'
