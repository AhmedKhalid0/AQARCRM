import logging
import requests
import json
from decimal import Decimal
from django.utils import timezone
from django.conf import settings
from .models import WhatsAppConfig, WhatsAppConversation, WhatsAppMessage, WhatsAppWebhookLog

logger = logging.getLogger(__name__)


def clean_phone_number(raw_phone: str) -> str:
    """تنظيف رقم الهاتف وتوحيد صيغته"""
    if not raw_phone:
        return ''
    digits = ''.join(c for c in str(raw_phone) if c.isdigit())
    # Handle Egypt international format: 201012345678 -> 01012345678
    if digits.startswith('20') and len(digits) == 12:
        return '0' + digits[2:]
    return digits


def format_for_meta(phone: str) -> str:
    """تحويل الرقم المحلي لصيغة Meta الدولية (E.164 بدون +)"""
    digits = ''.join(c for c in str(phone) if c.isdigit())
    if digits.startswith('0') and len(digits) == 11:
        return '2' + digits  # 010... -> 2010...
    if digits.startswith('20') and len(digits) == 12:
        return digits
    return digits


class MetaCloudApiService:
    """واجهة التخاطب البرمجية مع خوادم Meta WhatsApp Cloud API الرسمية"""
    BASE_URL = "https://graph.facebook.com/v20.0"

    def __init__(self, config=None):
        self.config = config or WhatsAppConfig.get_solo()
        self.phone_number_id = self.config.phone_number_id
        self.access_token = self.config.access_token

    def is_configured(self) -> bool:
        return bool(self.phone_number_id and self.access_token)

    def _headers(self):
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    def test_connection(self) -> dict:
        """اختبار الاتصال مع Meta والتحقق من صلاحية التوكن ورقم الهاتف"""
        if not self.is_configured():
            return {"status": "error", "message": "بيانات الربط غير مكتملة (Phone Number ID أو Access Token مفقود)."}
        
        url = f"{self.BASE_URL}/{self.phone_number_id}"
        try:
            response = requests.get(url, headers=self._headers(), timeout=10)
            if response.status_code == 200:
                data = response.json()
                return {
                    "status": "success",
                    "message": "تم الاتصال بنجاح مع سيرفرات Meta!",
                    "details": data
                }
            else:
                err = response.json().get('error', {}).get('message', response.text)
                return {"status": "error", "message": f"خطأ من Meta ({response.status_code}): {err}"}
        except Exception as e:
            return {"status": "error", "message": f"فشل الاتصال: {str(e)}"}

    def send_text_message(self, recipient_phone: str, text: str) -> dict:
        """إرسال رسالة نصية حرة للعميل (داخل نافذة الـ 24 ساعة)"""
        if not self.is_configured():
            return {"status": "error", "message": "WhatsApp API is not configured"}

        to_phone = format_for_meta(recipient_phone)
        url = f"{self.BASE_URL}/{self.phone_number_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_phone,
            "type": "text",
            "text": {
                "preview_url": True,
                "body": text
            }
        }
        try:
            response = requests.post(url, headers=self._headers(), json=payload, timeout=12)
            res_data = response.json()
            if response.status_code in [200, 201]:
                wamid = res_data.get("messages", [{}])[0].get("id", "")
                return {"status": "success", "wamid": wamid, "raw": res_data}
            else:
                err = res_data.get('error', {}).get('message', response.text)
                logger.error(f"Meta Send Message Error: {err}")
                return {"status": "error", "message": err, "raw": res_data}
        except Exception as e:
            logger.exception("Failed to send WhatsApp message via Meta API")
            return {"status": "error", "message": str(e)}

    def send_template_message(self, recipient_phone: str, template_name: str, language_code: str = "ar", components: list = None) -> dict:
        """إرسال رسالة قالب معتمد من Meta"""
        if not self.is_configured():
            return {"status": "error", "message": "WhatsApp API is not configured"}

        to_phone = format_for_meta(recipient_phone)
        url = f"{self.BASE_URL}/{self.phone_number_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_phone,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code},
                "components": components or []
            }
        }
        try:
            response = requests.post(url, headers=self._headers(), json=payload, timeout=12)
            res_data = response.json()
            if response.status_code in [200, 201]:
                wamid = res_data.get("messages", [{}])[0].get("id", "")
                return {"status": "success", "wamid": wamid, "raw": res_data}
            else:
                err = res_data.get('error', {}).get('message', response.text)
                return {"status": "error", "message": err, "raw": res_data}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def mark_message_as_read(self, message_id: str) -> bool:
        """إرسال إشعار قراءة الرسالة (علامتي الصح الزرقاء) إلى العميل"""
        if not self.is_configured() or not message_id:
            return False
        url = f"{self.BASE_URL}/{self.phone_number_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": message_id
        }
        try:
            requests.post(url, headers=self._headers(), json=payload, timeout=5)
            return True
        except Exception:
            return False


class WhatsAppIngestionService:
    """معالج الرسائل الواردة من إعلانات فيسبوك ومحادثات الواتساب وتحويلها لليدز"""

    @classmethod
    def process_webhook_payload(cls, payload: dict) -> dict:
        """معالجة حزمة الـ Webhook المستلمة من Meta بالكامل"""
        log_entry = WhatsAppWebhookLog.objects.create(
            event_type='unknown',
            payload=payload
        )

        try:
            entry_list = payload.get('entry', [])
            if not entry_list:
                log_entry.status = 'ignored_empty'
                log_entry.save(update_fields=['status'])
                return {"status": "ignored"}

            for entry in entry_list:
                for change in entry.get('changes', []):
                    value = change.get('value', {})
                    field = change.get('field', '')

                    # 1. Update message delivery & read statuses
                    statuses = value.get('statuses', [])
                    for st in statuses:
                        cls._handle_status_update(st)

                    # 2. Process incoming messages
                    messages = value.get('messages', [])
                    contacts = value.get('contacts', [])
                    contact_map = {c.get('wa_id'): c.get('profile', {}).get('name', '') for c in contacts}

                    for msg in messages:
                        cls._handle_incoming_message(msg, contact_map, value, log_entry)

            log_entry.status = 'processed'
            log_entry.save(update_fields=['status'])
            return {"status": "processed"}

        except Exception as e:
            logger.exception("Error processing WhatsApp webhook payload")
            log_entry.status = 'error'
            log_entry.error_details = str(e)
            log_entry.save(update_fields=['status', 'error_details'])
            return {"status": "error", "error": str(e)}

    @classmethod
    def _handle_status_update(cls, status_data: dict):
        """تحديث حالة تسليم وقراءة الرسالة (sent -> delivered -> read)"""
        wamid = status_data.get('id')
        status = status_data.get('status')
        if not wamid or not status:
            return

        msg = WhatsAppMessage.objects.filter(message_id=wamid).first()
        if msg:
            msg.status = status
            if status == 'failed':
                errors = status_data.get('errors', [{}])
                msg.error_message = errors[0].get('message', 'Failed') if errors else 'Failed'
            msg.save(update_fields=['status', 'error_message'])

    @classmethod
    def _handle_incoming_message(cls, msg_data: dict, contact_map: dict, value_data: dict, log_entry):
        """معالجة رسالة واردة من عميل وإنشاء ليد وتحديث المحادثة"""
        wamid = msg_data.get('id')
        sender_wa_id = msg_data.get('from', '')
        msg_type = msg_data.get('type', 'text')
        
        phone_clean = clean_phone_number(sender_wa_id)
        profile_name = contact_map.get(sender_wa_id, '') or ''
        
        # Extract message text / content
        text_content = ''
        media_url = ''
        media_id = ''
        media_mime = ''

        if msg_type == 'text':
            text_content = msg_data.get('text', {}).get('body', '').strip()
        elif msg_type in ['image', 'document', 'audio', 'video']:
            media_obj = msg_data.get(msg_type, {})
            text_content = media_obj.get('caption', '') or f"[{msg_type}]"
            media_id = media_obj.get('id', '')
            media_mime = media_obj.get('mime_type', '')
        elif msg_type == 'location':
            loc = msg_data.get('location', {})
            text_content = f"موقع جغرافي: {loc.get('name', '')} ({loc.get('latitude')}, {loc.get('longitude')})"
        else:
            text_content = f"[{msg_type}]"

        log_entry.sender_phone = phone_clean
        log_entry.event_type = f"msg_{msg_type}"
        log_entry.save(update_fields=['sender_phone', 'event_type'])

        # Extract Facebook / Instagram Ad Referral if message came from Click-to-WhatsApp Ad
        referral = msg_data.get('referral', {})
        ad_id = referral.get('source_id', '') or referral.get('ad_id', '')
        ad_title = referral.get('headline', '') or referral.get('body', '')
        ad_url = referral.get('source_url', '')

        # Prevent duplicate processing of the same message ID
        if WhatsAppMessage.objects.filter(message_id=wamid).exists():
            return

        # Find or create conversation
        conversation = WhatsAppConversation.objects.filter(phone=phone_clean).first()
        is_new_conversation = False

        if not conversation:
            is_new_conversation = True
            conversation = WhatsAppConversation.objects.create(
                phone=phone_clean,
                profile_name=profile_name,
                ad_id=ad_id,
                ad_title=ad_title,
                ad_source_url=ad_url,
            )
        else:
            if profile_name and not conversation.profile_name:
                conversation.profile_name = profile_name
            if ad_id and not conversation.ad_id:
                conversation.ad_id = ad_id
                conversation.ad_title = ad_title
                conversation.ad_source_url = ad_url

        # Check or Create Lead
        from apps.leads.models import Lead, LeadSource
        from apps.pipeline.models import Stage
        from apps.leads.distribution import auto_assign_lead

        config = WhatsAppConfig.get_solo()
        lead = conversation.lead

        if not lead:
            # Search by phone in Leads database
            lead = Lead.objects.filter(phone=phone_clean).first()
            if not lead and config.auto_create_lead:
                # Resolve or Create LeadSource
                source_name = "إعلانات فيسبوك واتساب" if ad_id else "واتساب وارد"
                source, _ = LeadSource.objects.get_or_create(
                    name=source_name,
                    defaults={'name_ar': source_name, 'is_active': True}
                )
                default_stage = Stage.objects.order_by('order').first()

                lead_name = profile_name.strip() if profile_name.strip() else f"عميل واتساب {phone_clean}"
                notes_text = f"قادم من إعلان فيسبوك: {ad_title}\nنص الاستفسار: {text_content}" if ad_title else f"رسالة واتساب واردة: {text_content}"

                lead = Lead.objects.create(
                    full_name=lead_name,
                    phone=phone_clean,
                    source=source,
                    current_stage=default_stage,
                    notes=notes_text,
                )

                # Auto-assign lead to sales agent using round robin / rule
                try:
                    auto_assign_lead(lead, force=True)
                    lead.refresh_from_db()
                except Exception:
                    pass

            if lead:
                conversation.lead = lead
                conversation.assigned_to = lead.assigned_to
        else:
            # Sync conversation assigned_to with lead assigned_to
            conversation.assigned_to = lead.assigned_to

        # Save Incoming WhatsApp Message
        WhatsAppMessage.objects.create(
            conversation=conversation,
            message_id=wamid,
            direction='inbound',
            message_type=msg_type,
            text=text_content,
            media_id=media_id,
            media_mime_type=media_mime,
            status='delivered',
            raw_payload=msg_data
        )

        # Update Conversation metadata and 24-hour service window
        conversation.last_message_at = timezone.now()
        conversation.last_message_preview = text_content[:200]
        conversation.unread_count += 1
        conversation.touch_window()
        conversation.save()

        # Send Real-Time In-App Notification to Assigned Agent
        if conversation.assigned_to:
            try:
                from apps.notifications.services import create_notification
                sender_display = lead.full_name if lead else (profile_name or phone_clean)
                create_notification(
                    user=conversation.assigned_to,
                    title="رسالة واتساب جديدة 💬",
                    message=f"رسالة من {sender_display}: {text_content[:60]}",
                    link=f"/whatsapp/inbox/?chat={conversation.pk}",
                    notification_type='whatsapp'
                )
            except Exception:
                pass

        # Send Instant Auto-Reply if enabled and this is first inbound message
        if config.auto_reply_enabled and config.auto_reply_text and is_new_conversation:
            cls.send_auto_reply(conversation, config.auto_reply_text)

    @classmethod
    def send_auto_reply(cls, conversation: WhatsAppConversation, reply_text: str):
        """إرسال الرد الترحيبي الآلي الفوري وحفظه كرسالة صادرة"""
        api = MetaCloudApiService()
        res = api.send_text_message(conversation.phone, reply_text)
        wamid = res.get('wamid') or f"auto_reply_{timezone.now().timestamp()}"

        WhatsAppMessage.objects.create(
            conversation=conversation,
            message_id=wamid,
            direction='outbound',
            message_type='text',
            text=reply_text,
            status='sent' if res.get('status') == 'success' else 'failed',
            error_message=res.get('message', '') if res.get('status') != 'success' else '',
            raw_payload=res
        )
        conversation.last_message_at = timezone.now()
        conversation.last_message_preview = f"رد آلي: {reply_text[:100]}"
        conversation.save(update_fields=['last_message_at', 'last_message_preview'])
