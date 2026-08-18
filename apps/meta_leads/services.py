import re
import logging
import requests
from decimal import Decimal
from django.utils import timezone
from .models import MetaLeadGenConfig, MetaLeadFormMapping, MetaLeadGenLog

logger = logging.getLogger(__name__)

GRAPH_API_VERSION = "v20.0"
GRAPH_API_BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"


class MetaGraphApiService:
    """خدمة الاتصال بـ Meta Graph API لجلب بيانات الاستمارات والتحقق من الصفحة"""

    @classmethod
    def get_lead_data(cls, leadgen_id, access_token=None):
        """
        جلب بيانات الليد كاملة من Meta Graph API باستخدام leadgen_id
        """
        if not access_token:
            config = MetaLeadGenConfig.get_solo()
            access_token = config.page_access_token

        if not access_token:
            logger.error("Meta Graph API: No Page Access Token configured.")
            return None

        url = f"{GRAPH_API_BASE_URL}/{leadgen_id}"
        params = {
            'access_token': access_token,
            'fields': 'created_time,id,ad_id,ad_name,adset_id,adset_name,campaign_id,campaign_name,form_id,field_data,page_id'
        }

        try:
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Meta Graph API error fetching lead {leadgen_id}: {response.status_code} - {response.text}")
                return None
        except Exception as e:
            logger.exception(f"Meta Graph API connection exception for lead {leadgen_id}: {e}")
            return None

    @classmethod
    def test_page_connection(cls, page_id=None, access_token=None):
        """
        اختبار صحة الاتصال بصفحة فيسبوك ورمز الوصول
        """
        config = MetaLeadGenConfig.get_solo()
        page_id = page_id or config.page_id
        access_token = access_token or config.page_access_token

        if not page_id or not access_token:
            return {
                'success': False,
                'error': 'يرجى إدخال معرف الصفحة (Page ID) ورمز الوصول (Access Token) أولاً.'
            }

        url = f"{GRAPH_API_BASE_URL}/{page_id}"
        params = {
            'access_token': access_token,
            'fields': 'id,name,category,link,verification_status'
        }

        try:
            response = requests.get(url, params=params, timeout=10)
            data = response.json()
            if response.status_code == 200 and 'id' in data:
                # Save updated page name
                if data.get('name') and config.page_name != data.get('name'):
                    config.page_name = data.get('name')
                    config.save(update_fields=['page_name'])
                return {
                    'success': True,
                    'page': data
                }
            else:
                err_msg = data.get('error', {}).get('message', response.text)
                return {
                    'success': False,
                    'error': f"فشل التحقق من Meta: {err_msg}"
                }
        except Exception as e:
            return {
                'success': False,
                'error': f"خطأ في الاتصال بالخادم: {str(e)}"
            }


class MetaLeadIngestionService:
    """خدمة استقبال ومعالجة استمارات إعلانات فيسبوك وتحويلها لعملاء (Leads)"""

    @staticmethod
    def clean_phone_number(raw_phone):
        """تنظيف وتوحيد رقم الهاتف لتنسيق محلي ودولي صحيح"""
        if not raw_phone:
            return ""
        # إزالة كافة الأحرف غير الرقمية ما عدا +
        cleaned = re.sub(r'[^\d+]', '', str(raw_phone).strip())
        
        # إزالة + أو 00 في البداية
        if cleaned.startswith('+'):
            cleaned = cleaned[1:]
        elif cleaned.startswith('00'):
            cleaned = cleaned[2:]
            
        # معالجة الرقم المصري القياسي
        if cleaned.startswith('20') and len(cleaned) == 12:
            cleaned = cleaned[2:]
            if not cleaned.startswith('0'):
                cleaned = '0' + cleaned
        elif len(cleaned) == 10 and cleaned.startswith('1'):
            cleaned = '0' + cleaned
            
        return cleaned

    @classmethod
    def _extract_field_values(cls, field_data_list):
        """
        استخراج الحقول القياسية والمخصصة من مصفوفة field_data القادمة من فيسبوك
        """
        extracted = {
            'full_name': '',
            'phone': '',
            'email': '',
            'project_name': '',
            'unit_type': '',
            'budget': '',
            'custom_fields': []
        }

        if not field_data_list or not isinstance(field_data_list, list):
            return extracted

        for item in field_data_list:
            name = (item.get('name') or '').lower().strip()
            values = item.get('values') or []
            val_str = values[0].strip() if values else ''
            if not val_str:
                continue

            # 1. Full Name
            if any(k in name for k in ['full_name', 'name', 'first_name', 'الاسم', 'اسمك']) and not extracted['full_name']:
                extracted['full_name'] = val_str
            # 2. Phone
            elif any(k in name for k in ['phone_number', 'phone', 'mobile', 'هاتف', 'موبايل', 'جوال']) and not extracted['phone']:
                extracted['phone'] = cls.clean_phone_number(val_str)
            # 3. Email
            elif any(k in name for k in ['email', 'بريد', 'ايميل']) and not extracted['email']:
                extracted['email'] = val_str
            # 4. Project
            elif any(k in name for k in ['project', 'مشروع', 'كمبوند', 'المشروع']) and not extracted['project_name']:
                extracted['project_name'] = val_str
            # 5. Unit Type
            elif any(k in name for k in ['unit_type', 'unit', 'نوع الوحدة', 'نوع_الوحدة', 'عقار']) and not extracted['unit_type']:
                extracted['unit_type'] = val_str
            # 6. Budget
            elif any(k in name for k in ['budget', 'ميزانية', 'السعر', 'المقدم']) and not extracted['budget']:
                extracted['budget'] = val_str
            else:
                extracted['custom_fields'].append(f"{item.get('name')}: {val_str}")

        return extracted

    @classmethod
    def process_leadgen_event(cls, leadgen_id, form_id, page_id=None, ad_id=None, raw_payload=None, lead_data_override=None):
        """
        معالجة حدث استلام ليد جديد من استمارة فيسبوك
        """
        config = MetaLeadGenConfig.get_solo()
        
        # 1. Check or Create MetaLeadGenLog
        log_entry, created = MetaLeadGenLog.objects.get_or_create(
            leadgen_id=leadgen_id,
            defaults={
                'form_id': form_id or '',
                'page_id': page_id or '',
                'ad_id': ad_id or '',
                'raw_data': raw_payload or {},
                'status': 'pending'
            }
        )

        # 2. Fetch Lead Data from Graph API (or use override in testing)
        lead_data = lead_data_override
        if not lead_data:
            lead_data = MetaGraphApiService.get_lead_data(leadgen_id)

        if not lead_data:
            log_entry.status = 'error'
            log_entry.error_message = 'فشل جلب بيانات الليد من Meta Graph API (تحقق من صلاحية Token).'
            log_entry.save(update_fields=['status', 'error_message'])
            return log_entry

        # Update log metadata from Graph API
        log_entry.raw_data = lead_data
        log_entry.ad_name = lead_data.get('ad_name', '') or log_entry.ad_name
        log_entry.campaign_id = lead_data.get('campaign_id', '') or log_entry.campaign_id
        log_entry.campaign_name = lead_data.get('campaign_name', '') or log_entry.campaign_name
        if not log_entry.ad_id and lead_data.get('ad_id'):
            log_entry.ad_id = lead_data.get('ad_id')

        # 3. Extract and normalize fields
        field_data = lead_data.get('field_data', [])
        extracted = cls._extract_field_values(field_data)

        full_name = extracted['full_name'] or f"عميل فيسبوك {leadgen_id[-6:]}"
        phone = extracted['phone']
        email = extracted['email']

        log_entry.full_name = full_name
        log_entry.phone = phone
        log_entry.email = email

        if not phone:
            log_entry.status = 'error'
            log_entry.error_message = 'لم يتم العثور على رقم هاتف صالح في بيانات الاستمارة.'
            log_entry.save()
            return log_entry

        # 4. Resolve Form Mapping & Preferred Project
        from apps.leads.models import Lead, LeadSource
        from apps.pipeline.models import Stage
        from apps.projects.models import Project, UnitType
        from apps.leads.distribution import auto_assign_lead

        form_mapping = MetaLeadFormMapping.objects.filter(form_id=form_id, is_active=True).first()
        preferred_project = None
        preferred_unit_type = None

        if form_mapping:
            log_entry.form_name = form_mapping.form_name
            preferred_project = form_mapping.project
            preferred_unit_type = form_mapping.default_unit_type

        # If project not from mapping, search by name from answers or campaign
        if not preferred_project and extracted['project_name']:
            preferred_project = Project.objects.filter(name__icontains=extracted['project_name'], is_active=True).first()

        if not preferred_unit_type and extracted['unit_type']:
            preferred_unit_type = UnitType.objects.filter(name_ar__icontains=extracted['unit_type']).first()

        # Build notes summary
        notes_lines = [
            f"📥 ليد قادم من استمارة فيسبوك (Meta Instant Form)",
            f"• معرف الاستمارة: {form_id}",
        ]
        if log_entry.campaign_name:
            notes_lines.append(f"• الحملة الإعلانية: {log_entry.campaign_name}")
        if log_entry.ad_name:
            notes_lines.append(f"• الإعلان: {log_entry.ad_name}")
        if extracted['budget']:
            notes_lines.append(f"• الميزانية المحددة: {extracted['budget']}")
        if extracted['custom_fields']:
            notes_lines.append("• إجابات الأسئلة المخصصة:")
            for cf in extracted['custom_fields']:
                notes_lines.append(f"   - {cf}")

        full_notes_text = "\n".join(notes_lines)

        # 5. Deduplication check
        existing_lead = Lead.objects.filter(phone=phone).first()

        if existing_lead:
            # Append interaction to existing lead
            existing_lead.notes = (existing_lead.notes + "\n\n" + full_notes_text).strip()
            if preferred_project and not existing_lead.preferred_project:
                existing_lead.preferred_project = preferred_project
            existing_lead.save(update_fields=['notes', 'preferred_project', 'updated_at'])

            log_entry.lead = existing_lead
            log_entry.status = 'duplicate'
            log_entry.save()

            # Record activity note
            from apps.activities.models import Activity, ActivityType
            note_type, _ = ActivityType.objects.get_or_create(
                name='note',
                defaults={'name_ar': 'ملاحظة', 'icon': 'bi-journal-text', 'color': '#6c757d', 'is_active': True}
            )
            Activity.objects.create(
                lead=existing_lead,
                activity_type=note_type,
                title=f"استفسار جديد من استمارة فيسبوك ({form_id})",
                description=full_notes_text,
                scheduled_at=timezone.now(),
                completed_at=timezone.now(),
                is_completed=True,
                created_by=existing_lead.assigned_to
            )
            return log_entry

        # 6. Create New Lead
        # Resolve LeadSource
        source = config.default_lead_source
        if not source:
            source_name = "إعلانات فيسبوك (استمارات)"
            source, _ = LeadSource.objects.get_or_create(
                name=source_name,
                defaults={'name_ar': source_name, 'is_active': True}
            )

        default_stage = Stage.objects.order_by('order').first()

        new_lead = Lead.objects.create(
            full_name=full_name,
            phone=phone,
            email=email,
            source=source,
            current_stage=default_stage,
            preferred_project=preferred_project,
            preferred_unit_type=preferred_unit_type,
            notes=full_notes_text,
        )

        # 7. Auto-Assignment
        if config.auto_distribute:
            try:
                auto_assign_lead(new_lead, force=True)
                new_lead.refresh_from_db()
            except Exception as e:
                logger.warning(f"Failed to auto-assign meta lead {new_lead.pk}: {e}")

        # 8. Trigger In-App Notification to assigned agent
        if new_lead.assigned_to:
            try:
                from apps.notifications.models import Notification
                proj_label = f" لمشروع {preferred_project.name}" if preferred_project else ""
                Notification.objects.create(
                    recipient=new_lead.assigned_to,
                    title="🚨 عميل جديد من إعلانات فيسبوك",
                    message=f"تم استلام وتعيين عميل جديد: {new_lead.full_name} ({new_lead.phone}){proj_label} قادم من استمارة فيسبوك.",
                    link=f"/leads/{new_lead.pk}/"
                )
            except Exception as e:
                logger.warning(f"Notification create error: {e}")

        # 9. Update Log
        log_entry.lead = new_lead
        log_entry.status = 'processed'
        log_entry.save()

        return log_entry
