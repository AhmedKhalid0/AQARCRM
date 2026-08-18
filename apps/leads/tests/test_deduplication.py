import pytest
from decimal import Decimal
from django.urls import reverse
from django.contrib.auth.models import User
from apps.accounts.models import UserProfile, Role
from apps.leads.models import Lead, LeadSource, LeadDocument, LeadAuditLog
from apps.pipeline.models import Stage, LeadStageHistory
from apps.activities.models import Activity, ActivityType
from apps.payments.models import Invoice
from apps.client_requests.models import ClientRequest, RequestStatus
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.leads.deduplication import (
    normalize_phone,
    get_phone_variants,
    find_duplicate_leads,
    scan_all_duplicates,
    merge_leads,
)


@pytest.mark.django_db
class TestLeadDeduplicationAndMerge:
    @pytest.fixture
    def setup_data(self):
        admin_role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير النظام'})
        agent_role, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'})

        admin = User.objects.create_superuser(username='admin_lead_dedup', password='password')
        admin_p, _ = UserProfile.objects.get_or_create(user=admin, defaults={'role': admin_role})
        admin_p.role = admin_role
        admin_p.save()

        agent = User.objects.create_user(username='agent_lead_dedup', password='password')
        agent_p, _ = UserProfile.objects.get_or_create(user=agent, defaults={'role': agent_role})
        agent_p.role = agent_role
        agent_p.save()

        stage, _ = Stage.objects.get_or_create(name='new', defaults={'name_ar': 'جديد', 'order': 1})
        source, _ = LeadSource.objects.get_or_create(name='facebook', defaults={'name_ar': 'فيسبوك'})
        act_type, _ = ActivityType.objects.get_or_create(name='call', defaults={'name_ar': 'مكالمة هاتفية'})
        req_status, _ = RequestStatus.objects.get_or_create(name='new', defaults={'name_ar': 'طلب جديد', 'order': 1})

        project, _ = Project.objects.get_or_create(name='مشروع الياسمين', defaults={'location': 'التجمع الخامس'})
        unit_type, _ = UnitType.objects.get_or_create(name='apartment', defaults={'name_ar': 'شقة'})
        unit_status, _ = UnitStatus.objects.get_or_create(name='available', defaults={'name_ar': 'متاحة'})
        unit, _ = Unit.objects.get_or_create(
            project=project, unit_number='U-101',
            defaults={'unit_type': unit_type, 'status': unit_status, 'price': 3000000, 'area': 150}
        )

        return {
            'admin': admin,
            'agent': agent,
            'stage': stage,
            'source': source,
            'act_type': act_type,
            'req_status': req_status,
            'project': project,
            'unit': unit,
        }

    def test_phone_normalization(self):
        assert normalize_phone("01012345678") == "01012345678"
        assert normalize_phone("+201012345678") == "01012345678"
        assert normalize_phone("00201012345678") == "01012345678"
        assert normalize_phone("201012345678") == "01012345678"
        assert normalize_phone("  010-1234-5678  ") == "01012345678"
        # Arabic-Indic digits: ٠١٠١٢٣٤٥٦٧٨
        assert normalize_phone("٠١٠١٢٣٤٥٦٧٨") == "01012345678"

    def test_find_duplicate_leads(self, setup_data):
        stage = setup_data['stage']
        source = setup_data['source']
        agent = setup_data['agent']

        lead1 = Lead.objects.create(
            full_name="محمود أحمد",
            phone="01011223344",
            phone_alt="01155667788",
            email="mahmoud@test.com",
            national_id="29001011234567",
            current_stage=stage,
            source=source,
            assigned_to=agent,
        )

        # 1. Search by exact phone
        matches = find_duplicate_leads(phone="01011223344")
        assert len(matches) == 1
        assert matches[0]['id'] == lead1.id

        # 2. Search by international phone variant
        matches_intl = find_duplicate_leads(phone="+201011223344")
        assert len(matches_intl) == 1
        assert matches_intl[0]['id'] == lead1.id

        # 3. Search by secondary phone
        matches_alt = find_duplicate_leads(phone="01155667788")
        assert len(matches_alt) == 1

        # 4. Search by National ID
        matches_nid = find_duplicate_leads(national_id="29001011234567")
        assert len(matches_nid) == 1

        # 5. Search by Email
        matches_em = find_duplicate_leads(email="mahmoud@test.com")
        assert len(matches_em) == 1

        # 6. Exclude self
        matches_exc = find_duplicate_leads(phone="01011223344", exclude_id=lead1.id)
        assert len(matches_exc) == 0

    def test_scan_all_duplicates(self, setup_data):
        stage = setup_data['stage']
        
        # Create duplicate pair
        lead1 = Lead.objects.create(
            full_name="علي مصطفى",
            phone="01099887766",
            current_stage=stage,
        )
        lead2 = Lead.objects.create(
            full_name="علي م. مصطفى",
            phone="01099887766",
            current_stage=stage,
        )

        scan_result = scan_all_duplicates()
        assert scan_result['groups_count'] >= 1
        assert scan_result['affected_leads_count'] >= 2

        found_group = any(lead1.id in g['lead_ids'] and lead2.id in g['lead_ids'] for g in scan_result['groups'])
        assert found_group is True

    def test_merge_leads_atomic(self, setup_data):
        stage = setup_data['stage']
        source = setup_data['source']
        agent = setup_data['agent']
        admin = setup_data['admin']
        act_type = setup_data['act_type']
        req_status = setup_data['req_status']
        unit = setup_data['unit']

        # Primary Lead
        primary = Lead.objects.create(
            full_name="كريم حسن الأساسي",
            phone="01234567890",
            notes="ملاحظة العميل الأساسي.",
            current_stage=stage,
            source=source,
            assigned_to=agent,
        )

        # Duplicate Lead
        duplicate = Lead.objects.create(
            full_name="كريم حسن المكرر",
            phone="01234567890",
            phone_alt="01099881122",
            email="karim.dup@test.com",
            national_id="29505051234567",
            notes="ملاحظة هامة من العميل المكرر.",
            current_stage=stage,
            source=source,
            assigned_to=agent,
        )

        # Create relations on duplicate lead
        act = Activity.objects.create(
            lead=duplicate,
            activity_type=act_type,
            title="مكالمة سابقة مع المكرر",
            created_by=agent
        )

        inv = Invoice.objects.create(
            invoice_number="INV-DUP-01",
            lead=duplicate,
            unit=unit,
            unit_price=3000000,
            total_amount=3000000,
            status='active',
            created_by=admin
        )

        req = ClientRequest.objects.create(
            lead=duplicate,
            status=req_status,
            description="طلب شقة 150م بالتجمع"
        )

        doc = LeadDocument.objects.create(
            lead=duplicate,
            title="صورة بطاقة العميل المكرر",
            file="test_doc.pdf",
            uploaded_by=agent
        )

        sh = LeadStageHistory.objects.create(
            lead=duplicate,
            from_stage=None,
            to_stage=stage,
            changed_by=agent,
            notes="سجل مرحلة سابق"
        )

        dup_id = duplicate.id

        # Perform merge
        stats = merge_leads(
            primary_lead=primary,
            duplicate_leads=[duplicate],
            user=admin
        )

        assert stats['activities_transferred'] == 1
        assert stats['invoices_transferred'] == 1
        assert stats['requests_transferred'] == 1
        assert stats['documents_transferred'] == 1
        assert stats['stage_history_transferred'] == 1

        # Duplicate lead is deleted
        assert not Lead.objects.filter(pk=dup_id).exists()

        # Relations re-pointed to primary
        act.refresh_from_db()
        assert act.lead == primary

        inv.refresh_from_db()
        assert inv.lead == primary

        req.refresh_from_db()
        assert req.lead == primary

        doc.refresh_from_db()
        assert doc.lead == primary

        sh.refresh_from_db()
        assert sh.lead == primary

        # Primary Lead fields auto-filled and notes combined
        primary.refresh_from_db()
        assert primary.phone_alt == "01099881122"
        assert primary.email == "karim.dup@test.com"
        assert primary.national_id == "29505051234567"
        assert "ملاحظة العميل الأساسي" in primary.notes
        assert "ملاحظة هامة من العميل المكرر" in primary.notes

        # Audit log written to primary lead
        audit = LeadAuditLog.objects.filter(lead=primary, action='دمج عميل').first()
        assert audit is not None
        assert f"#{dup_id}" in audit.changes

    def test_api_check_duplicate_view(self, client, setup_data):
        agent = setup_data['agent']
        stage = setup_data['stage']
        client.force_login(agent)

        Lead.objects.create(
            full_name="ياسر جلال",
            phone="01012399999",
            current_stage=stage,
        )

        url = reverse('api_check_duplicate') + "?phone=01012399999"
        res = client.get(url)
        assert res.status_code == 200
        data = res.json()
        assert data['has_duplicate'] is True
        assert data['count'] == 1
        assert data['matches'][0]['full_name'] == "ياسر جلال"

    def test_lead_duplicates_and_merge_views(self, client, setup_data):
        admin = setup_data['admin']
        stage = setup_data['stage']
        client.force_login(admin)

        l1 = Lead.objects.create(full_name="عميل 1", phone="01511223344", current_stage=stage)
        l2 = Lead.objects.create(full_name="عميل 2", phone="01511223344", current_stage=stage)

        # 1. Duplicates Scanner view
        res_list = client.get(reverse('lead_duplicates'))
        assert res_list.status_code == 200
        assert 'كشف وحصر العملاء المكررين' in res_list.content.decode('utf-8')

        # 2. Merge Detail GET view
        res_merge_get = client.get(reverse('lead_merge_detail', args=[l1.id, l2.id]))
        assert res_merge_get.status_code == 200
        assert f'#{l1.id}' in res_merge_get.content.decode('utf-8')
        assert f'#{l2.id}' in res_merge_get.content.decode('utf-8')

        # 3. Merge POST execution
        post_data = {
            'primary_id': l1.id,
            'secondary_id': l2.id,
            'chosen_full_name': 'عميل 1 الموحد',
            'chosen_phone': '01511223344',
            'notes_merge_option': 'combine',
        }
        res_merge_post = client.post(reverse('lead_merge'), data=post_data)
        assert res_merge_post.status_code == 302
        assert res_merge_post.url == reverse('lead_detail', args=[l1.id])

        # l2 deleted, l1 updated
        assert not Lead.objects.filter(pk=l2.id).exists()
        l1.refresh_from_db()
        assert l1.full_name == 'عميل 1 الموحد'
