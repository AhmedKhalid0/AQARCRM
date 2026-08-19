import pytest
from decimal import Decimal
from django.utils import timezone
from django.urls import reverse
from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.leads.models import Lead
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.payments.models import Invoice, Installment, InstallmentPayment
from apps.activities.models import Activity
from apps.cheques.models import Cheque, ChequePortfolio, ChequeActionLog
from apps.cheques.services import ChequeBatchService, ChequePortfolioService, ChequeLifecycleService


@pytest.mark.django_db
class TestChequesModule:

    @pytest.fixture(autouse=True)
    def setup_data(self):
        self.role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير'})
        self.user = User.objects.create_user(username='test_finance', password='password123')
        self.profile = UserProfile.objects.create(user=self.user, role=self.role)

        self.stage, _ = Stage.objects.get_or_create(name='contract_signed', defaults={'name_ar': 'تم التعاقد', 'order': 5})
        self.unit_type, _ = UnitType.objects.get_or_create(name='apartment', defaults={'name_ar': 'شقة'})
        self.unit_status, _ = UnitStatus.objects.get_or_create(name='sold', defaults={'name_ar': 'تم البيع'})
        self.project = Project.objects.create(name='كمبوند النخيل', is_active=True)
        self.unit = Unit.objects.create(
            project=self.project,
            unit_number='A-101',
            unit_type=self.unit_type,
            price=Decimal('1500000'),
            area=Decimal('150'),
            status=self.unit_status
        )
        self.lead = Lead.objects.create(
            full_name='محمد خالد الدسوقي',
            phone='01099887766',
            current_stage=self.stage,
            assigned_to=self.user
        )
        self.invoice = Invoice.objects.create(
            invoice_number='CON-00101',
            lead=self.lead,
            unit=self.unit,
            unit_price=Decimal('1500000'),
            total_amount=Decimal('1500000'),
            paid_amount=Decimal('0'),
            status='active',
            created_by=self.user
        )
        self.inst1 = Installment.objects.create(
            invoice=self.invoice,
            installment_number=1,
            label='مقدم حجز',
            amount=Decimal('300000'),
            paid_amount=Decimal('0'),
            due_date=timezone.now().date(),
            status='pending'
        )
        self.inst2 = Installment.objects.create(
            invoice=self.invoice,
            installment_number=2,
            label='قسط 1',
            amount=Decimal('200000'),
            paid_amount=Decimal('0'),
            due_date=timezone.now().date() + timezone.timedelta(days=90),
            status='pending'
        )
        self.inst3 = Installment.objects.create(
            invoice=self.invoice,
            installment_number=3,
            label='قسط 2',
            amount=Decimal('200000'),
            paid_amount=Decimal('0'),
            due_date=timezone.now().date() + timezone.timedelta(days=180),
            status='pending'
        )

    def test_batch_generate_cheques_from_invoice(self):
        """اختبار التوليد التلقائي لدفتر الشيكات المتسلسل وربطه بالأقساط"""
        cheques = ChequeBatchService.generate_cheques_from_invoice(
            invoice=self.invoice,
            starting_number='100501',
            bank_name='البنك التجاري الدولي CIB',
            branch='فرع التجمع الخامس',
            drawer_name='محمد خالد',
            user=self.user
        )

        assert len(cheques) == 3
        assert cheques[0].cheque_number == '100501'
        assert cheques[1].cheque_number == '100502'
        assert cheques[2].cheque_number == '100503'

        # Verify mapping
        assert cheques[0].installment == self.inst1
        assert cheques[0].amount == Decimal('300000')
        assert cheques[0].bank_name == 'البنك التجاري الدولي CIB'
        assert cheques[0].status == 'in_safe'

        # Verify ActionLog
        logs = ChequeActionLog.objects.filter(cheque=cheques[0])
        assert logs.exists()
        assert logs.first().action == 'created'

    def test_create_cheque_portfolio_and_totals(self):
        """اختبار تجميع الشيكات في حافظة إيداع بنكية واحتساب الإجماليات"""
        chqs = ChequeBatchService.generate_cheques_from_invoice(
            invoice=self.invoice,
            starting_number='200101',
            bank_name='بنك مصر',
            user=self.user
        )

        selected_ids = [chqs[0].pk, chqs[1].pk]
        portfolio = ChequePortfolioService.create_portfolio(
            cheque_ids=selected_ids,
            depositing_bank='البنك الأهلي المصري',
            bank_account_number='1100223344',
            submission_date=timezone.now().date(),
            delivered_by=self.user,
            bank_receiver_name='أحمد مندور',
            user=self.user
        )

        assert portfolio.portfolio_number.startswith('PORT-')
        assert portfolio.status == 'sent_to_bank'
        assert portfolio.cheques_count == 2
        assert portfolio.total_amount == Decimal('500000')

        # Check cheques updated
        chqs[0].refresh_from_db()
        assert chqs[0].status == 'in_portfolio'
        assert chqs[0].portfolio == portfolio

    def test_collect_cheque_syncs_installment_and_invoice(self):
        """اختبار تحصيل الشيك وانعكاسه التلقائي على القسط والعقد وسند القبض"""
        chqs = ChequeBatchService.generate_cheques_from_invoice(
            invoice=self.invoice,
            starting_number='300101',
            bank_name='QNB الأهلي',
            user=self.user
        )
        chq = chqs[0]

        # Put in portfolio first
        portfolio = ChequePortfolioService.create_portfolio(
            cheque_ids=[chq.pk],
            depositing_bank='QNB',
            user=self.user
        )
        chq.refresh_from_db()

        # Collect cheque
        today = timezone.now().date()
        collected_chq = ChequeLifecycleService.collect_cheque(
            cheque=chq,
            collection_date=today,
            user=self.user,
            notes='تم الصرف بالحساب'
        )

        assert collected_chq.status == 'collected'
        assert collected_chq.collection_date == today

        # Check Installment is now paid
        self.inst1.refresh_from_db()
        assert self.inst1.status == 'paid'
        assert self.inst1.paid_amount == Decimal('300000')
        assert self.inst1.payment_method == 'شيك'

        # Check InstallmentPayment record created
        payment_record = InstallmentPayment.objects.filter(installment=self.inst1).first()
        assert payment_record is not None
        assert payment_record.amount == Decimal('300000')
        assert payment_record.payment_method == 'شيك'

        # Check Invoice paid amount updated
        self.invoice.refresh_from_db()
        assert self.invoice.paid_amount == Decimal('300000')

        # Check Portfolio progress
        portfolio.refresh_from_db()
        assert portfolio.status == 'fully_collected'
        assert portfolio.progress_percentage == 100

    def test_bounce_cheque_creates_activity_and_overdue(self):
        """اختبار ارتداد الشيك وتحديث القسط وإنشاء نشاط تحصيل فوري"""
        chqs = ChequeBatchService.generate_cheques_from_invoice(
            invoice=self.invoice,
            starting_number='400101',
            bank_name='بنك القاهرة',
            user=self.user
        )
        chq = chqs[0]

        bounced_chq = ChequeLifecycleService.bounce_cheque(
            cheque=chq,
            bounce_reason='عدم كفاية الرصيد',
            user=self.user
        )

        assert bounced_chq.status == 'bounced'
        assert bounced_chq.bounce_reason == 'عدم كفاية الرصيد'

        # Check Installment is marked overdue
        self.inst1.refresh_from_db()
        assert self.inst1.status == 'overdue'

        # Check Activity created for Lead
        activity = Activity.objects.filter(lead=self.lead, activity_type__name='cheque_bounce').first()
        assert activity is not None
        assert 'ارتداد شيك' in activity.title
        assert 'عدم كفاية الرصيد' in activity.description

    def test_replace_cheque(self):
        """اختبار استبدال الشيك القديم بشيك جديد لنفس القسط"""
        chqs = ChequeBatchService.generate_cheques_from_invoice(
            invoice=self.invoice,
            starting_number='500101',
            bank_name='بنك الإسكندرية',
            user=self.user
        )
        old_chq = chqs[0]

        new_chq = ChequeLifecycleService.replace_cheque(
            old_cheque=old_chq,
            new_cheque_number='999001',
            new_bank_name='البنك التجاري الدولي',
            new_branch='المهندسين',
            user=self.user,
            notes='تم الاستبدال بناء على طلب العميل'
        )

        old_chq.refresh_from_db()
        assert old_chq.status == 'replaced'
        assert old_chq.replacement_cheque == new_chq

        assert new_chq.cheque_number == '999001'
        assert new_chq.status == 'in_safe'
        assert new_chq.installment == self.inst1

    def test_cheques_views(self, client):
        """اختبار واجهات الشيكات ولوحة التحكم وصفحة الطباعة"""
        client.force_login(self.user)

        # Batch generate
        chqs = ChequeBatchService.generate_cheques_from_invoice(
            invoice=self.invoice,
            starting_number='600101',
            bank_name='CIB',
            user=self.user
        )
        portfolio = ChequePortfolioService.create_portfolio(
            cheque_ids=[chqs[0].pk],
            depositing_bank='CIB',
            user=self.user
        )

        # Dashboard View
        resp = client.get(reverse('cheques_dashboard'))
        assert resp.status_code == 200
        assert 'لوحة متابعة الشيكات' in resp.content.decode('utf-8')

        # List View
        resp = client.get(reverse('cheques_list'))
        assert resp.status_code == 200
        assert 'سجل الشيكات العام' in resp.content.decode('utf-8')

        # Detail View
        resp = client.get(reverse('cheque_detail', args=[chqs[0].pk]))
        assert resp.status_code == 200
        assert chqs[0].cheque_number in resp.content.decode('utf-8')

        # Portfolio List & Detail View
        resp = client.get(reverse('portfolio_list'))
        assert resp.status_code == 200
        resp = client.get(reverse('portfolio_detail', args=[portfolio.pk]))
        assert resp.status_code == 200

        # Printable Bank Slip View
        resp = client.get(reverse('portfolio_print', args=[portfolio.pk]))
        assert resp.status_code == 200
        assert 'حافظة إيداع شيكات برسم التحصيل' in resp.content.decode('utf-8')

        # AJAX Collect
        resp = client.post(reverse('cheque_collect_ajax', args=[chqs[0].pk]), {
            'collection_date': str(timezone.now().date()),
            'notes': 'OK'
        })
        assert resp.status_code == 200
        assert resp.json()['success'] is True

    def test_cheque_batch_generate_view(self, client):
        """اختبار صفحة توليد شيكات الأقساط من العقد مع التحديد اليدوي للأقساط (GET و POST)"""
        client.force_login(self.user)
        url = reverse('cheque_batch_generate', args=[self.invoice.pk])

        # 1. GET Request
        resp = client.get(url)
        assert resp.status_code == 200
        content = resp.content.decode('utf-8')
        assert 'توليد شيكات أقساط العقد' in content
        assert self.invoice.invoice_number in content
        assert 'selected_installments' in content

        # 2. POST with specific 2 installments selected
        inst_ids = [self.inst1.pk, self.inst2.pk]
        post_data = {
            'starting_number': '700101',
            'bank_name': 'بنك مصر',
            'branch': 'فرع الدقي',
            'drawer_name': self.lead.full_name,
            'drawer_account_no': '1234567890',
            'selected_installments': inst_ids
        }
        resp = client.post(url, data=post_data)
        assert resp.status_code == 302  # redirect to invoice_detail
        
        # Only 2 cheques created for inst1 and inst2
        created_chqs = Cheque.objects.filter(invoice=self.invoice, bank_name='بنك مصر').order_by('cheque_number')
        assert created_chqs.count() == 2
        assert created_chqs[0].cheque_number == '700101'
        assert created_chqs[0].installment == self.inst1
        assert created_chqs[1].cheque_number == '700102'
        assert created_chqs[1].installment == self.inst2

        # 3. POST with remaining 3rd installment
        post_data_remaining = {
            'starting_number': '700103',
            'bank_name': 'بنك مصر',
            'branch': 'فرع الدقي',
            'drawer_name': self.lead.full_name,
            'drawer_account_no': '1234567890',
            'selected_installments': [self.inst3.pk]
        }
        resp = client.post(url, data=post_data_remaining)
        assert resp.status_code == 302
        assert Cheque.objects.filter(invoice=self.invoice, bank_name='بنك مصر').count() == 3

        # 4. POST with no installments selected should return error
        resp = client.post(url, data={
            'starting_number': '800000',
            'bank_name': 'CIB',
        })
        assert resp.status_code == 200
        assert 'يرجى تحديد قسط واحد على الأقل' in resp.content.decode('utf-8')


