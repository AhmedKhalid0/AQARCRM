import json
import logging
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
    - POST: لاستقبال الرسائل وتحديثات الحالة.
    """

    def get(self, request, *args, **kwargs):
        """التحقق الأمني الأولي لربط الـ Webhook مع منصة مطوري Meta"""
        mode = request.GET.get('hub.mode')
        token = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')

        config = WhatsAppConfig.get_solo()
        expected_token = config.verify_token or 'aqar_crm_meta_webhook_secret_2026'

        if mode == 'subscribe' and token == expected_token:
            logger.info("Meta Webhook verified successfully.")
            return HttpResponse(challenge, content_type='text/plain', status=200)

        logger.warning(f"Meta Webhook verification failed. Token received: {token}")
        return HttpResponse("Verification token mismatch", status=403)

    def post(self, request, *args, **kwargs):
        """معالجة الحزم والرسائل الواردة من Meta"""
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

