import hashlib
import hmac
import json
import logging
import os
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from .models import WhatsAppConfig
from .services import WhatsAppIngestionService

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name='dispatch')
class MetaWebhookView(View):
    """
    نقطة استقبال إشعارات Meta الرسمية (Meta WhatsApp Cloud API Webhook).
    - GET: للتحقق من ملكية الـ Webhook بواسطة Meta Challenge.
    - POST: لاستقبال الرسائل وتحديثات الحالة مع التحقق من توقيع Meta HMAC-SHA256.
    """

    def get(self, request, *args, **kwargs):
        """التحقق الأمني الأولي لربط الـ Webhook مع منصة مطوري Meta"""
        mode = request.GET.get('hub.mode')
        token = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')

        config = WhatsAppConfig.get_solo()
        expected_token = (config.verify_token or '').strip() or os.getenv('WHATSAPP_WEBHOOK_VERIFY_TOKEN', '').strip()

        if mode == 'subscribe' and expected_token and hmac.compare_digest(token or '', expected_token):
            logger.info("Meta Webhook verified successfully.")
            return HttpResponse(challenge or '', content_type='text/plain', status=200)

        logger.warning("Meta Webhook verification failed.")
        return HttpResponse("Verification token mismatch", status=403)

    def post(self, request, *args, **kwargs):
        """معالجة الحزم والرسائل الواردة من Meta"""
        config = WhatsAppConfig.get_solo()
        app_secret = (config.app_secret or '').strip()
        if app_secret:
            signature_header = request.headers.get('X-Hub-Signature-256', '').strip()
            expected_signature = 'sha256=' + hmac.new(
                app_secret.encode('utf-8'),
                request.body,
                hashlib.sha256
            ).hexdigest()
            if not signature_header or not hmac.compare_digest(signature_header, expected_signature):
                logger.warning("Meta WhatsApp Webhook rejected: missing or invalid X-Hub-Signature-256.")
                return JsonResponse({"error": "Invalid signature"}, status=403)

        try:
            payload = json.loads(request.body.decode('utf-8'))
        except Exception as e:
            logger.error(f"Invalid JSON payload received in Meta webhook: {e}")
            return JsonResponse({"status": "invalid_json"}, status=400)

        # Process payload asynchronously or via ingestion service
        result = WhatsAppIngestionService.process_webhook_payload(payload)
        return JsonResponse({"status": "EVENT_RECEIVED", "result": result}, status=200)


class SendWhatsAppMessageAPIView(View):
    """إرسال رسالة واتساب للعميل عبر REST API"""
    def post(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({'error': 'غير مصرح.'}, status=401)
        if hasattr(request.user, 'broker_employee_profile'):
            return JsonResponse({'error': 'غير مصرح لحسابات البروكرز بإرسال رسائل واتساب.'}, status=403)
        try:
            data = json.loads(request.body.decode('utf-8'))
        except Exception:
            data = request.POST

        phone = data.get('phone')
        message = data.get('message')
        lead_id = data.get('lead_id')

        if not phone or not message:
            return JsonResponse({'error': 'رقم الهاتف ونص الرسالة مطلوبان.'}, status=400)

        from .services import WhatsAppCloudApiService
        lead = None
        if lead_id:
            from apps.leads.models import Lead
            lead = Lead.objects.filter(pk=lead_id).first()

        res = WhatsAppCloudApiService.send_text_message(recipient_phone=phone, message_text=message, lead=lead)
        return JsonResponse(res, status=200 if res.get('success') else 400)

