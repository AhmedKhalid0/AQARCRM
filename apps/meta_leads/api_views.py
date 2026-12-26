import hashlib
import hmac
import json
import logging
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from .models import MetaLeadGenConfig
from .services import MetaLeadIngestionService

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name='dispatch')
class MetaLeadGenWebhookView(View):
    """
    نقطة استقبال الـ Webhook الرسمي من Meta لـ Lead Generation Ads
    """

    def get(self, request, *args, **kwargs):
        """
        التحقق من صحة الـ Webhook عند إضافته في Meta for Developers (Webhook Challenge)
        """
        mode = request.GET.get('hub.mode')
        token = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')

        config = MetaLeadGenConfig.get_solo()
        expected_token = (config.verify_token or '').strip()

        if mode == 'subscribe' and expected_token and hmac.compare_digest(token or '', expected_token):
            logger.info("Meta LeadGen Webhook challenge verified successfully.")
            return HttpResponse(challenge or '', content_type='text/plain', status=200)

        logger.warning("Meta LeadGen Webhook verification failed.")
        return HttpResponse('Verification token mismatch', status=403)

    def post(self, request, *args, **kwargs):
        """
        استقبال إشعار ليد جديد من استمارة فيسبوك/إنستجرام مع التحقق من توقيع Meta HMAC-SHA256
        """
        config = MetaLeadGenConfig.get_solo()
        app_secret = (config.app_secret or '').strip()
        if app_secret:
            signature_header = request.headers.get('X-Hub-Signature-256', '').strip()
            expected_signature = 'sha256=' + hmac.new(
                app_secret.encode('utf-8'),
                request.body,
                hashlib.sha256
            ).hexdigest()
            if not signature_header or not hmac.compare_digest(signature_header, expected_signature):
                logger.warning("Meta LeadGen Webhook rejected: missing or invalid X-Hub-Signature-256.")
                return JsonResponse({'error': 'Invalid signature'}, status=403)

        try:
            body_unicode = request.body.decode('utf-8')
            payload = json.loads(body_unicode) if body_unicode else {}
        except Exception as e:
            logger.error(f"Invalid JSON payload in Meta LeadGen webhook: {e}")
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

        logger.info(f"Meta LeadGen Webhook received: {json.dumps(payload)[:500]}")

        entry_list = payload.get('entry', [])
        processed_count = 0

        for entry in entry_list:
            changes = entry.get('changes', [])
            for change in changes:
                field = change.get('field')
                if field == 'leadgen':
                    val = change.get('value', {})
                    leadgen_id = str(val.get('leadgen_id', '')).strip()
                    form_id = str(val.get('form_id', '')).strip()
                    page_id = str(val.get('page_id', '')).strip()
                    ad_id = str(val.get('ad_id', '')).strip()

                    if leadgen_id:
                        MetaLeadIngestionService.process_leadgen_event(
                            leadgen_id=leadgen_id,
                            form_id=form_id,
                            page_id=page_id,
                            ad_id=ad_id,
                            raw_payload=payload
                        )
                        processed_count += 1

        return JsonResponse({'status': 'success', 'processed': processed_count}, status=200)
