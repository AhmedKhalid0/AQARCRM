import re
import json
import uuid
import base64
import socket
import ipaddress
import urllib.request
import urllib.parse
import urllib.error
from decimal import Decimal
from django.utils import timezone
from django.db import transaction
from .models import SMSGatewayConfig, SMSTemplate, SMSMessageLog, SMSCampaign
from apps.settings_app.models import SystemSettings
from apps.activities.models import Activity, ActivityType


def _is_disallowed_ip(ip_obj) -> bool:
    """Returns True if the IP address is loopback, private, link-local, multicast, reserved, or unspecified."""
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped:
        ip_obj = ip_obj.ipv4_mapped
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def _validate_external_http_url(url: str) -> str:
    """
    Validates that a configured SMS gateway URL uses http/https and resolves strictly
    to public external IP addresses (blocks file://, loopback, RFC1918, cloud metadata, IPv6 ::1, etc.).
    Raises ValueError if invalid or disallowed.
    """
    if not url or not isinstance(url, str):
        raise ValueError("رابط البوابة المخصصة غير صالح.")

    cleaned_url = url.strip()
    parsed = urllib.parse.urlparse(cleaned_url)

    if parsed.scheme.lower() not in ('http', 'https'):
        raise ValueError("يُسمح فقط ببروتوكول HTTP أو HTTPS لرابط البوابة المخصصة.")

    hostname = parsed.hostname
    if not hostname:
        raise ValueError("رابط البوابة المخصصة لا يحتوي على اسم مضيف (hostname) صالح.")

    lowered_host = hostname.lower().rstrip('.')
    if (
        lowered_host in ('localhost', 'localhost.localdomain')
        or lowered_host.endswith('.local')
        or lowered_host.endswith('.internal')
    ):
        raise ValueError("غير مسموح بالاتصال بعناوين الشبكة المحلية أو الداخلية.")

    # Direct IP literal check first
    try:
        ip_literal = ipaddress.ip_address(hostname.split('%', 1)[0])
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if _is_disallowed_ip(ip_literal):
            raise ValueError("غير مسموح بالاتصال بعناوين IP داخلية أو محجوزة (SSRF Blocked).")
        return cleaned_url

    # Resolve DNS and verify every resolved IP address
    port = parsed.port or (443 if parsed.scheme.lower() == 'https' else 80)
    try:
        addr_info = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"تعذر تحليل اسم النطاق ({hostname}): {exc}")

    if not addr_info:
        raise ValueError("لم يتم العثور على عنوان IP صالح لنطاق البوابة المخصصة.")

    for _, _, _, _, sockaddr in addr_info:
        ip_str = str(sockaddr[0]).split('%', 1)[0]
        ip_obj = ipaddress.ip_address(ip_str)
        if _is_disallowed_ip(ip_obj):
            raise ValueError("غير مسموح بالاتصال بعناوين IP داخلية أو محجوزة (SSRF Blocked).")

    return cleaned_url


class _SafeHTTPRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Validates HTTP redirect targets against SSRF before following them."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_external_http_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _urlopen_validated(req, timeout: int = 15):
    """Opens an already-validated HTTP(S) request while also blocking SSRF via HTTP redirects."""
    if getattr(urllib.request.urlopen, '__module__', '') == 'urllib.request':
        opener = urllib.request.build_opener(_SafeHTTPRedirectHandler())
        return opener.open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


class PhoneNormalizer:
    """معالجة وتنسيق أرقام الهواتف المصرية والدولية"""

    @classmethod
    def normalize(cls, phone_str: str) -> str:
        if not phone_str:
            return ""
        # Remove all whitespace, dashes, dots, brackets
        cleaned = re.sub(r'[\s\-\(\)\.]', '', str(phone_str).strip())

        # Egyptian local format (e.g. 01012345678 -> +201012345678)
        if cleaned.startswith('01') and len(cleaned) in (10, 11):
            return '+2' + cleaned
        elif cleaned.startswith('201') and len(cleaned) in (11, 12):
            return '+' + cleaned
        elif cleaned.startswith('00201'):
            return '+' + cleaned[2:]
        elif not cleaned.startswith('+') and cleaned.isdigit():
            # If 10 digits starting with 1 (Egypt without leading 0)
            if cleaned.startswith('1') and len(cleaned) == 10:
                return '+20' + cleaned
            return '+' + cleaned
        return cleaned


class SMSCharacterCounter:
    """احتساب عدد الحروف ولغة الرسالة وعدد الأجزاء (SMS Parts)"""

    @classmethod
    def analyze(cls, text: str) -> dict:
        text = text or ""
        length = len(text)

        # Check if contains Arabic characters
        is_arabic = bool(re.search(r'[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]', text))

        if is_arabic:
            # Arabic SMS (UCS-2 encoding)
            if length <= 70:
                parts = 1 if length > 0 else 0
                max_per_part = 70
                remaining = 70 - length
            else:
                max_per_part = 67
                parts = (length + 66) // 67
                remaining = (parts * 67) - length
        else:
            # GSM-7 English SMS
            if length <= 160:
                parts = 1 if length > 0 else 0
                max_per_part = 160
                remaining = 160 - length
            else:
                max_per_part = 153
                parts = (length + 152) // 153
                remaining = (parts * 153) - length

        return {
            'char_count': length,
            'is_arabic': is_arabic,
            'parts_count': max(1, parts) if length > 0 else 0,
            'max_per_part': max_per_part,
            'remaining_in_part': remaining,
            'encoding': 'Unicode (UCS-2 / Arabic)' if is_arabic else 'GSM-7 (English/Latin)'
        }


class SMSTemplateRenderer:
    """دمج المتغيرات بالنص الحقيقي"""

    @classmethod
    def render(cls, template_text: str, context: dict = None) -> str:
        if not template_text:
            return ""
        context = context or {}

        # Default system context
        try:
            settings = SystemSettings.get_settings()
            company_name = settings.company_name if hasattr(settings, 'company_name') else 'AQAR CRM'
        except Exception:
            company_name = 'AQAR CRM'

        defaults = {
            'full_name': 'العميل العزيز',
            'phone': '',
            'company_name': company_name,
            'assigned_agent': 'فريق المبيعات',
            'project_name': '',
            'unit_number': '',
            'due_date': '',
            'amount': '',
            'invoice_number': '',
        }

        merged = {**defaults, **context}

        rendered = template_text
        for key, val in merged.items():
            placeholder = f"{{{key}}}"
            rendered = rendered.replace(placeholder, str(val or ''))

        return rendered


class BaseSMSProvider:
    """الواجهة الأساسية لمزودات الرسائل النصية"""

    def __init__(self, config: SMSGatewayConfig):
        self.config = config

    def send_sms(self, to_phone: str, message_text: str, sender_id: str = None) -> tuple[bool, str, str]:
        """
        Returns: (success: bool, provider_message_id: str, error_message: str)
        """
        raise NotImplementedError

    def check_balance(self) -> tuple[Decimal, str]:
        return Decimal('0.00'), 'EGP'


class MockSimulatorSMSProvider(BaseSMSProvider):
    """مزود المحاكاة والتجربة (Mock Provider) للتطوير والاختبار الداخلي"""

    def send_sms(self, to_phone: str, message_text: str, sender_id: str = None) -> tuple[bool, str, str]:
        mock_id = f"SIM-{uuid.uuid4().hex[:12].upper()}"
        return True, mock_id, ""

    def check_balance(self) -> tuple[Decimal, str]:
        return Decimal('1000.00'), 'EGP'


class TwilioSMSProvider(BaseSMSProvider):
    """مزود خدمة Twilio الدولي"""

    def send_sms(self, to_phone: str, message_text: str, sender_id: str = None) -> tuple[bool, str, str]:
        if not self.config.account_sid or not self.config.auth_token:
            return False, "", "بيانات اعتماد Twilio غير مكتملة (Account SID / Auth Token مفقودة)"

        from_sender = self.config.from_number or self.config.sender_id or sender_id
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.config.account_sid}/Messages.json"

        data = urllib.parse.urlencode({
            'To': to_phone,
            'From': from_sender,
            'Body': message_text
        }).encode('utf-8')

        req = urllib.request.Request(url, data=data, method='POST')
        # Basic Auth
        import base64
        credentials = f"{self.config.account_sid}:{self.config.auth_token}"
        base64_credentials = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')
        req.add_header('Authorization', f'Basic {base64_credentials}')

        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                res_body = response.read().decode('utf-8')
                res_json = json.loads(res_body)
                sid = res_json.get('sid', '')
                return True, sid, ""
        except urllib.error.HTTPError as e:
            err_content = e.read().decode('utf-8')
            try:
                err_json = json.loads(err_content)
                err_msg = err_json.get('message', str(e))
            except Exception:
                err_msg = str(e)
            return False, "", f"خطأ Twilio ({e.code}): {err_msg}"
        except Exception as e:
            return False, "", f"تعذر الاتصال بـ Twilio: {str(e)}"


class VictoryLinkSMSProvider(BaseSMSProvider):
    """1. مزود خدمة VictoryLink المصري المحلي"""

    def send_sms(self, to_phone: str, message_text: str, sender_id: str = None) -> tuple[bool, str, str]:
        username = self.config.account_sid
        password = self.config.auth_token
        sender = self.config.sender_id or sender_id or 'AQAR'

        if not username or not password:
            return False, "", "بيانات اعتماد VictoryLink غير مكتملة (Username/Password مفقودة)"

        # VictoryLink HTTP GET Endpoint
        base_url = "https://smsvas.vlserv.com/KannelSMS/SendSMS.aspx"
        params = {
            'UserName': username,
            'Password': password,
            'SMSText': message_text,
            'SMSLang': 'A' if SMSCharacterCounter.analyze(message_text)['is_arabic'] else 'E',
            'SMSSender': sender,
            'SMSReceiver': to_phone.replace('+', '')
        }

        query_string = urllib.parse.urlencode(params)
        full_url = f"{base_url}?{query_string}"

        try:
            req = urllib.request.Request(full_url, method='GET')
            with urllib.request.urlopen(req, timeout=15) as response:
                res_text = response.read().decode('utf-8').strip()
                if '0' in res_text or 'success' in res_text.lower() or 'accepted' in res_text.lower():
                    return True, f"VL-{uuid.uuid4().hex[:8]}", ""
                return False, "", f"استجابة VictoryLink: {res_text}"
        except Exception as e:
            return False, "", f"تعذر الاتصال بـ VictoryLink: {str(e)}"


class SMSMisrProvider(BaseSMSProvider):
    """2. مزود خدمة SMS Misr (إس إم إس مصر - smsmisr.com)"""

    def send_sms(self, to_phone: str, message_text: str, sender_id: str = None) -> tuple[bool, str, str]:
        username = self.config.account_sid
        password = self.config.auth_token
        sender = self.config.sender_id or sender_id or 'AQAR'

        if not username or not password:
            return False, "", "بيانات اعتماد SMS Misr غير مكتملة (Username/Password مفقودة)"

        endpoint = "https://smsmisr.com/api/webapi/"
        is_ar = SMSCharacterCounter.analyze(message_text)['is_arabic']
        
        # 2 = Arabic, 1 = English/GSM7
        params = {
            'username': username,
            'password': password,
            'sender': sender,
            'mobile': to_phone.replace('+', ''),
            'message': message_text,
            'language': 2 if is_ar else 1,
            'environment': 1  # 1 = Live production
        }

        query_string = urllib.parse.urlencode(params)
        full_url = f"{endpoint}?{query_string}"

        try:
            req = urllib.request.Request(full_url, method='POST')
            with urllib.request.urlopen(req, timeout=15) as response:
                res_text = response.read().decode('utf-8').strip()
                # SMS Misr codes: 1901 = Success, or JSON response
                if '1901' in res_text or 'code":1901' in res_text or 'success' in res_text.lower():
                    return True, f"MISR-{uuid.uuid4().hex[:8]}", ""
                return False, "", f"استجابة SMS Misr: {res_text}"
        except Exception as e:
            return False, "", f"تعذر الاتصال بـ SMS Misr: {str(e)}"


class VodafoneEgyptSMSProvider(BaseSMSProvider):
    """3. مزود خدمة Vodafone Egypt SMS Gateway (فودافون مصر للأعمال)"""

    def send_sms(self, to_phone: str, message_text: str, sender_id: str = None) -> tuple[bool, str, str]:
        sender = self.config.sender_id or sender_id or 'AQAR'
        if self.config.custom_api_url:
            try:
                endpoint = _validate_external_http_url(self.config.custom_api_url)
            except ValueError as e:
                return False, "", f"رابط غير آمن مرفوض أمنياً: {str(e)}"
        else:
            endpoint = "https://messaging.vodafone.com.eg/api/v1/messages"
        
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
        if self.config.api_key:
            headers['Authorization'] = f"Bearer {self.config.api_key}"
        elif self.config.account_sid and self.config.auth_token:
            auth_str = f"{self.config.account_sid}:{self.config.auth_token}"
            encoded = base64.b64encode(auth_str.encode('utf-8')).decode('utf-8')
            headers['Authorization'] = f"Basic {encoded}"

        payload = json.dumps({
            'sender': sender,
            'receiver': to_phone.replace('+', ''),
            'message': message_text
        }).encode('utf-8')

        try:
            req = urllib.request.Request(endpoint, data=payload, headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=15) as response:
                res_body = response.read().decode('utf-8')
                return True, f"VF-{uuid.uuid4().hex[:8]}", ""
        except urllib.error.HTTPError as e:
            return False, "", f"خطأ Vodafone Gateway ({e.code}): {e.reason}"
        except Exception as e:
            return False, "", f"تعذر الاتصال بـ Vodafone Egypt: {str(e)}"


class OrangeEgyptSMSProvider(BaseSMSProvider):
    """4. مزود خدمة Orange Egypt SMS (أورانج مصر للأعمال)"""

    def send_sms(self, to_phone: str, message_text: str, sender_id: str = None) -> tuple[bool, str, str]:
        sender = self.config.sender_id or sender_id or 'AQAR'
        if self.config.custom_api_url:
            try:
                endpoint = _validate_external_http_url(self.config.custom_api_url)
            except ValueError as e:
                return False, "", f"رابط غير آمن مرفوض أمنياً: {str(e)}"
        else:
            endpoint = "https://bulksms.orange.eg/api/sms/send"

        headers = {'Content-Type': 'application/json'}
        if self.config.api_key:
            headers['Authorization'] = f"Bearer {self.config.api_key}"
        elif self.config.account_sid and self.config.auth_token:
            auth_str = f"{self.config.account_sid}:{self.config.auth_token}"
            encoded = base64.b64encode(auth_str.encode('utf-8')).decode('utf-8')
            headers['Authorization'] = f"Basic {encoded}"

        payload = json.dumps({
            'username': self.config.account_sid,
            'password': self.config.auth_token,
            'sender': sender,
            'recipient': to_phone.replace('+', ''),
            'message': message_text
        }).encode('utf-8')

        try:
            req = urllib.request.Request(endpoint, data=payload, headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=15) as response:
                res_body = response.read().decode('utf-8')
                return True, f"ORG-{uuid.uuid4().hex[:8]}", ""
        except urllib.error.HTTPError as e:
            return False, "", f"خطأ Orange Gateway ({e.code}): {e.reason}"
        except Exception as e:
            return False, "", f"تعذر الاتصال بـ Orange Egypt: {str(e)}"


class CequensSMSProvider(BaseSMSProvider):
    """5. مزود خدمة CEQUENS (سيكوينز مصر - Cairo CPaaS)"""

    def send_sms(self, to_phone: str, message_text: str, sender_id: str = None) -> tuple[bool, str, str]:
        api_token = self.config.api_key or self.config.auth_token
        sender = self.config.sender_id or sender_id or 'AQAR'

        if not api_token:
            return False, "", "مفتاح API Key الخاص بـ CEQUENS مفقود"

        endpoint = "https://api.cequens.com/sms/v1/messages"
        headers = {
            'Authorization': f"Bearer {api_token}",
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

        payload = json.dumps({
            'senderName': sender,
            'messageType': 'text',
            'recipients': to_phone.replace('+', ''),
            'messageText': message_text
        }).encode('utf-8')

        try:
            req = urllib.request.Request(endpoint, data=payload, headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=15) as response:
                res_body = response.read().decode('utf-8')
                return True, f"CEQ-{uuid.uuid4().hex[:8]}", ""
        except urllib.error.HTTPError as e:
            return False, "", f"خطأ CEQUENS Gateway ({e.code}): {e.reason}"
        except Exception as e:
            return False, "", f"تعذر الاتصال بـ CEQUENS: {str(e)}"


class GenericHTTPSMSProvider(BaseSMSProvider):
    """مزود مخصص عبر أي HTTP/REST API"""

    def send_sms(self, to_phone: str, message_text: str, sender_id: str = None) -> tuple[bool, str, str]:
        if not self.config.custom_api_url:
            return False, "", "رابط الـ API المخصص غير محدد"

        try:
            validated_url = _validate_external_http_url(self.config.custom_api_url)
        except ValueError as e:
            return False, "", f"رابط غير آمن مرفوض أمنياً: {str(e)}"

        sender = self.config.sender_id or sender_id or 'AQAR'
        payload_str = self.config.custom_payload_template
        payload_str = payload_str.replace('{to}', to_phone).replace('{text}', message_text).replace('{sender}', sender)

        headers = {}
        if self.config.custom_headers_json:
            try:
                headers = json.loads(self.config.custom_headers_json)
            except Exception:
                headers = {'Content-Type': 'application/json'}

        method = self.config.custom_http_method.upper()

        try:
            if method == 'POST':
                data = payload_str.encode('utf-8')
                req = urllib.request.Request(validated_url, data=data, headers=headers, method='POST')
            else:
                # GET with params
                params = {'to': to_phone, 'text': message_text, 'sender': sender}
                sep = '&' if '?' in validated_url else '?'
                url = f"{validated_url}{sep}{urllib.parse.urlencode(params)}"
                req = urllib.request.Request(url, headers=headers, method='GET')

            with _urlopen_validated(req, timeout=15) as response:
                res_body = response.read().decode('utf-8')
                return True, f"GEN-{uuid.uuid4().hex[:8]}", ""
        except urllib.error.HTTPError as e:
            return False, "", f"خطأ HTTP Gateway ({e.code}): {e.reason}"
        except Exception as e:
            return False, "", f"تعذر الإرسال عبر البوابة المخصصة: {str(e)}"


class SMSGatewayFactory:
    """مصنع المزودات لتحديد المزود النشط"""

    @classmethod
    def get_provider(cls) -> BaseSMSProvider:
        config = SMSGatewayConfig.get_solo()
        p = config.provider

        if p == 'twilio':
            return TwilioSMSProvider(config)
        elif p == 'victorylink':
            return VictoryLinkSMSProvider(config)
        elif p == 'smsmisr':
            return SMSMisrProvider(config)
        elif p == 'vodafone':
            return VodafoneEgyptSMSProvider(config)
        elif p == 'orange':
            return OrangeEgyptSMSProvider(config)
        elif p == 'cequens':
            return CequensSMSProvider(config)
        elif p == 'generic_http':
            return GenericHTTPSMSProvider(config)
        else:
            return MockSimulatorSMSProvider(config)


class SMSService:
    """خدمة إدارة وإرسال الرسائل الفردية والجماعية"""

    @classmethod
    @transaction.atomic
    def send_single_sms(cls, phone: str, message_text: str, lead=None, user=None, campaign=None, sender_id: str = None) -> tuple[bool, SMSMessageLog]:
        """إرسال رسالة فردية وتوثيقها"""
        config = SMSGatewayConfig.get_solo()
        norm_phone = PhoneNormalizer.normalize(phone)
        analysis = SMSCharacterCounter.analyze(message_text)

        provider = SMSGatewayFactory.get_provider()
        sender = sender_id or config.sender_id

        success, msg_id, error_msg = provider.send_sms(norm_phone, message_text, sender_id=sender)

        status = 'sent' if success else 'failed'

        log = SMSMessageLog.objects.create(
            recipient_phone=norm_phone or phone,
            lead=lead,
            message_body=message_text,
            provider=config.provider,
            sender_id=sender,
            status=status,
            parts_count=analysis['parts_count'],
            cost_or_units=Decimal(str(analysis['parts_count'])),
            provider_message_id=msg_id,
            error_message=error_msg,
            campaign=campaign,
            sent_by=user
        )

        # Log Activity on Lead Timeline if linked
        if lead and success:
            try:
                sms_act_type, _ = ActivityType.objects.get_or_create(
                    name='sms',
                    defaults={'name_ar': 'رسالة SMS', 'icon': 'bi-chat-left-text', 'is_active': True}
                )
                Activity.objects.create(
                    lead=lead,
                    activity_type=sms_act_type,
                    title=f"إرسال رسالة SMS ({sender})",
                    description=message_text,
                    is_completed=True,
                    completed_at=timezone.now(),
                    created_by=user,
                    assigned_to=user or lead.assigned_to
                )
            except Exception:
                pass

        return success, log

    @classmethod
    def send_bulk_sms(cls, lead_ids: list = None, custom_phones: list = None, message_body: str = "", template: SMSTemplate = None, user=None, campaign_title: str = "", target_description: str = "") -> dict:
        """
        إرسال رسائل جماعية للعملاء المحددين مع تخصيص الاسم والبيانات لكل عميل
        """
        from apps.leads.models import Lead

        campaign = SMSCampaign.objects.create(
            title=campaign_title.strip() or f"حملة رسائل - {timezone.now().strftime('%Y-%m-%d %H:%M')}",
            target_description=target_description.strip(),
            template=template,
            message_body=message_body or (template.message_body if template else ""),
            total_recipients=0,
            sent_count=0,
            failed_count=0,
            created_by=user
        )

        sent_count = 0
        failed_count = 0
        total_count = 0
        logs = []

        # 1. Process Selected Leads
        if lead_ids:
            leads = Lead.objects.filter(pk__in=lead_ids).select_related('assigned_to', 'current_stage')
            for lead in leads:
                if not lead.phone:
                    continue

                total_count += 1
                context = {
                    'full_name': lead.full_name,
                    'phone': lead.phone,
                    'assigned_agent': lead.assigned_to.get_full_name() if lead.assigned_to else 'فريق المبيعات',
                }

                text_to_send = SMSTemplateRenderer.render(campaign.message_body, context)
                success, log = cls.send_single_sms(
                    phone=lead.phone,
                    message_text=text_to_send,
                    lead=lead,
                    user=user,
                    campaign=campaign
                )
                logs.append(log)
                if success:
                    sent_count += 1
                else:
                    failed_count += 1

        # 2. Process Custom Extra Phone Numbers
        if custom_phones:
            for ph in custom_phones:
                ph_str = str(ph).strip()
                if not ph_str:
                    continue

                total_count += 1
                text_to_send = SMSTemplateRenderer.render(campaign.message_body, {'phone': ph_str})
                success, log = cls.send_single_sms(
                    phone=ph_str,
                    message_text=text_to_send,
                    lead=None,
                    user=user,
                    campaign=campaign
                )
                logs.append(log)
                if success:
                    sent_count += 1
                else:
                    failed_count += 1

        # Update campaign totals
        campaign.total_recipients = total_count
        campaign.sent_count = sent_count
        campaign.failed_count = failed_count
        campaign.save(update_fields=['total_recipients', 'sent_count', 'failed_count'])

        return {
            'total': total_count,
            'sent': sent_count,
            'failed': failed_count,
            'campaign': campaign,
            'logs': logs
        }
