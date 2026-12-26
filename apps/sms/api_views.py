"""
SMS API Views.
"""
from rest_framework import viewsets, filters, status
from rest_framework.views import APIView
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from apps.accounts.permissions import IsInternalCRMUser, HasModulePermission, ModulePermission
from .models import SMSTemplate, SMSCampaign, SMSMessageLog
from .serializers import SMSTemplateSerializer, SMSCampaignSerializer, SMSMessageLogSerializer
from .services import SMSService, PhoneNormalizer
from apps.leads.models import Lead

SMS_MANAGER_ROLES = ['admin', 'sales_manager']


class SMSTemplateViewSet(viewsets.ModelViewSet):
    """قوالب رسائل SMS"""
    queryset = SMSTemplate.objects.all()
    serializer_class = SMSTemplateSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['category', 'is_active']
    search_fields = ['title', 'message_body']

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsInternalCRMUser(), HasModulePermission('sms', 'send', allowed_roles=SMS_MANAGER_ROLES)]
        return [IsInternalCRMUser(), HasModulePermission('sms', 'view', allowed_roles=SMS_MANAGER_ROLES)]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class SMSCampaignViewSet(viewsets.ReadOnlyModelViewSet):
    """سجلات حملات الرسائل الجماعية"""
    queryset = SMSCampaign.objects.select_related('template', 'created_by').all()
    serializer_class = SMSCampaignSerializer
    permission_classes = [IsInternalCRMUser, ModulePermission]
    module_id = 'sms'
    module_action_map = {'GET': 'view'}
    allowed_roles = SMS_MANAGER_ROLES
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['template']
    search_fields = ['title', 'message_body']
    ordering_fields = ['created_at', 'total_recipients']


class SMSMessageLogViewSet(viewsets.ReadOnlyModelViewSet):
    """سجلات الرسائل الفردية والمرسلة"""
    queryset = SMSMessageLog.objects.select_related('lead', 'sent_by', 'campaign').all()
    serializer_class = SMSMessageLogSerializer
    permission_classes = [IsInternalCRMUser, ModulePermission]
    module_id = 'sms'
    module_action_map = {'GET': 'view'}
    allowed_roles = SMS_MANAGER_ROLES
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'lead', 'provider', 'campaign']
    search_fields = ['recipient_phone', 'message_body', 'lead__full_name']
    ordering_fields = ['sent_at']


from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers as drf_serializers


class SendSMSAPIView(APIView):
    """إرسال رسالة SMS فورية لرقم أو عميل"""
    permission_classes = [IsInternalCRMUser, ModulePermission]
    module_id = 'sms'
    module_action_map = {'POST': 'send'}
    allowed_roles = SMS_MANAGER_ROLES

    @extend_schema(
        summary="إرسال رسالة SMS فورية",
        description="إرسال رسالة نصية قصيرة فورية عبر بوابة الرسائل المعتمدة لرقم هاتف أو لعميل محدد.",
        request=inline_serializer(
            name='SendSMSRequest',
            fields={
                'phone': drf_serializers.CharField(required=False, help_text='رقم الهاتف المستلم'),
                'message': drf_serializers.CharField(help_text='نص الرسالة'),
                'lead_id': drf_serializers.IntegerField(required=False, help_text='معرف العميل (اختياري)'),
            }
        ),
        responses={
            200: inline_serializer(
                name='SendSMSResponse',
                fields={
                    'message': drf_serializers.CharField(),
                    'log_id': drf_serializers.IntegerField(allow_null=True),
                    'provider': drf_serializers.CharField(),
                    'status': drf_serializers.CharField(),
                }
            )
        }
    )
    def post(self, request):
        phone = request.data.get('phone')
        message = request.data.get('message')
        lead_id = request.data.get('lead_id')

        lead = None
        if lead_id:
            try:
                lead = Lead.objects.get(pk=lead_id)
                if not phone:
                    phone = lead.phone
            except Lead.DoesNotExist:
                return Response({'error': 'العميل المحدد غير موجود.'}, status=status.HTTP_404_NOT_FOUND)

        if not phone or not message:
            return Response({'error': 'رقم الهاتف ونص الرسالة مطلوبان.'}, status=status.HTTP_400_BAD_REQUEST)

        success, log = SMSService.send_single_sms(
            phone=phone,
            message_text=message,
            lead=lead,
            user=request.user
        )

        if success:
            return Response({
                'message': 'تم إرسال الرسالة بنجاح.',
                'log_id': log.id,
                'provider': log.provider,
                'status': log.status
            })
        else:
            return Response({
                'error': log.error_message or 'فشل إرسال الرسالة.',
                'log_id': log.id,
                'status': log.status
            }, status=status.HTTP_400_BAD_REQUEST)

