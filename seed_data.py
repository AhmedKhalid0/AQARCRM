import os
import django
import random
from datetime import timedelta
from django.utils import timezone
from faker import Faker

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.development')
django.setup()

from django.contrib.auth.models import User
from apps.accounts.models import UserProfile, Role
from apps.projects.models import Project, Unit, UnitType, UnitStatus, UnitPricing
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage, LeadStageHistory
from apps.activities.models import Activity, ActivityType
from apps.client_requests.models import ClientRequest, RequestStatus
from apps.payments.models import Payment, PaymentStatus, PaymentType, PaymentPlanTemplate, Invoice, Installment, InstallmentPayment

def seed():
    fake = Faker('ar_AA')

    print("Deleting old demo data...")
    InstallmentPayment.objects.all().delete()
    Installment.objects.all().delete()
    Invoice.objects.all().delete()
    PaymentPlanTemplate.objects.all().delete()
    UnitPricing.objects.all().delete()
    Payment.objects.all().delete()
    ClientRequest.objects.all().delete()
    Activity.objects.all().delete()
    LeadStageHistory.objects.all().delete()
    Lead.objects.all().delete()
    Unit.objects.all().delete()
    Project.objects.all().delete()
    UserProfile.objects.filter(user__username__startswith='sales_').delete()
    User.objects.filter(username__startswith='sales_').delete()

    print("Seeding database with realistic Arabic data...")

    # Ensure Roles
    sales_role, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مندوب مبيعات', 'description': 'مندوب مبيعات'})

    # 1. Create 10 Sales Agents
    print("Creating Sales Agents...")
    sales_agents = []
    # Real Arabic names for sales agents
    agent_names = [
        ("أحمد", "محمود"), ("محمد", "سعيد"), ("عمر", "طارق"), ("كريم", "حسن"), 
        ("مصطفى", "كمال"), ("سارة", "أحمد"), ("نورهان", "عادل"), ("ياسمين", "خالد"), 
        ("فاطمة", "الزهراء"), ("محمود", "عثمان")
    ]
    for i, (fname, lname) in enumerate(agent_names):
        username = f"sales_{i+1}"
        user, created = User.objects.get_or_create(username=username, defaults={
            'first_name': fname,
            'last_name': lname,
            'email': f"{fname.lower()}.{lname.lower()}@aqarcrm.com",
            'is_staff': True,
        })
        if created:
            user.set_password('123456')
            user.save()
            profile, _ = UserProfile.objects.get_or_create(user=user, defaults={'role': sales_role})
            profile.role = sales_role
            profile.phone = f"+2010{random.randint(1000000, 9999999)}"
            profile.save()
        sales_agents.append(user)

    # Ensure Unit Types & Statuses
    print("Ensuring Unit Types & Statuses...")
    types_data = [
        ('apartment', 'شقة'), ('villa', 'فيلا'), ('twin_house', 'توين هاوس'), ('town_house', 'تاون هاوس'),
        ('office', 'مكتب إداري'), ('clinic', 'عيادة طبية'), ('shop', 'محل تجاري')
    ]
    unit_types = []
    for name, name_ar in types_data:
        ut, _ = UnitType.objects.get_or_create(name=name, defaults={'name_ar': name_ar})
        unit_types.append(ut)

    status_data = [
        ('Available', 'متاح', '#28a745'),
        ('Reserved', 'محجوز', '#ffc107'),
        ('Sold', 'مباع', '#dc3545')
    ]
    unit_statuses = []
    for i, (name, name_ar, color) in enumerate(status_data):
        us, _ = UnitStatus.objects.get_or_create(name=name, defaults={'name_ar': name_ar, 'color': color, 'order': i})
        unit_statuses.append(us)

    # 2. Create 5 Realistic Projects
    print("Creating Projects...")
    admin_user = User.objects.filter(is_superuser=True).first() or sales_agents[0]
    projects_data = [
        ("ماونتن فيو آي سيتي", "التجمع الخامس, القاهرة الجديدة", "ماونتن فيو", "كمبوند سكني متكامل الخدمات يضم مساحات خضراء شاسعة وبحيرات صناعية، مصمم بأحدث الطرز المعمارية لتوفير حياة راقية وهادئة."),
        ("سيليا", "العاصمة الإدارية الجديدة", "مجموعة طلعت مصطفى", "مشروع متكامل في قلب العاصمة الإدارية الجديدة، يتميز بموقع استراتيجي وتصميم عصري يلبي كافة احتياجات الأسرة."),
        ("بادية", "السادس من أكتوبر", "بالم هيلز للتعمير", "مدينة ذكية متكاملة في غرب القاهرة تقدم مفهوم جديد للحياة العصرية مع مساحات خضراء وخدمات تعليمية وترفيهية."),
        ("مراسي", "سيدي عبدالرحمن, الساحل الشمالي", "إعمار مصر", "أرقى القرى السياحية في الساحل الشمالي، تتميز بشواطئ رملية خلابة وتصميمات مستوحاة من العمارة المتوسطية."),
        ("زد إيست", "التجمع الخامس, شارع التسعين", "أورا ديفيلوبرز", "كمبوند يجمع بين الرقي والرفاهية، يضم نادي رياضي ضخم ووحدات سكنية متنوعة تناسب جميع الأذواق.")
    ]
    
    projects = []
    for name, location, dev, desc in projects_data:
        project, _ = Project.objects.get_or_create(name=name, defaults={
            'location': location,
            'description': desc,
            'developer': dev,
            'created_by': admin_user
        })
        projects.append(project)

    # 3. Create 100 Units
    print("Creating Units...")
    for _ in range(100):
        project = random.choice(projects)
        unit_number = f"{random.choice(['A', 'B', 'C', 'D'])}-{random.randint(1, 20)}{random.randint(1, 5)}"
        Unit.objects.get_or_create(project=project, unit_number=unit_number, defaults={
            'unit_type': random.choice(unit_types),
            'status': random.choices(unit_statuses, weights=[60, 15, 25], k=1)[0],
            'area': random.randint(80, 450),
            'price': random.randint(2000000, 25000000),
            'bedrooms': random.randint(1, 6),
            'bathrooms': random.randint(1, 5),
            'floor': str(random.randint(0, 10)),
            'view': random.choice(['إطلالة على الحديقة', 'إطلالة على البحيرة', 'شارع رئيسي', 'لاند سكيب', 'حمامات سباحة'])
        })

    # Ensure Sources and Stages
    print("Ensuring Sources and Stages...")
    sources = []
    for name in ['إعلانات فيسبوك', 'إعلانات جوجل', 'ترشيح من عميل', 'مكالمات باردة', 'الموقع الإلكتروني', 'انستجرام']:
        ls, _ = LeadSource.objects.get_or_create(name=name, defaults={'name_ar': name})
        sources.append(ls)

    stages = list(Stage.objects.filter(is_active=True).order_by('order'))

    # 4. Create Leads (Pipelines)
    print("Creating Leads...")
    now = timezone.now()
    leads = []
    for _ in range(150):
        agent = random.choice(sales_agents)
        stage = random.choice(stages)
        source = random.choice(sources)
        created_at = now - timedelta(days=random.randint(0, 60))
        
        phone = f"+201{random.choice(['0','1','2','5'])}{random.randint(1000000, 9999999)}"
        
        loss_reason = ''
        if stage.is_lost:
            loss_reason = random.choice(['السعر مرتفع جداً مقارنة بالميزانية', 'يبحث عن استلام فوري', 'اشترى في مشروع منافس', 'تم الاتصال ولم يرد لعدة مرات', 'المساحات المتاحة لا تناسبه', 'ألغى فكرة الشراء حالياً'])

        lead = Lead.objects.create(
            full_name=fake.name(),
            phone=phone,
            email=fake.email() if random.random() > 0.5 else '',
            source=source,
            assigned_to=agent,
            created_by=admin_user,
            current_stage=stage,
            budget_min=random.randint(2000000, 5000000),
            budget_max=random.randint(5000000, 15000000),
            preferred_project=random.choice(projects) if random.random() > 0.3 else None,
            loss_reason=loss_reason
        )
        Lead.objects.filter(pk=lead.pk).update(created_at=created_at, updated_at=created_at)
        lead.refresh_from_db()
        leads.append(lead)
        
        # Create history
        LeadStageHistory.objects.create(
            lead=lead,
            from_stage=None,
            to_stage=stages[0],
            changed_by=admin_user,
            changed_at=created_at,
            notes='تم تسجيل العميل في النظام'
        )
        if stage != stages[0]:
            change_time = created_at + timedelta(days=random.randint(1, 10))
            if change_time > now:
                change_time = now
            LeadStageHistory.objects.create(
                lead=lead,
                from_stage=stages[0],
                to_stage=stage,
                changed_by=agent,
                changed_at=change_time,
                notes=loss_reason if stage.is_lost else 'تقدم في مسار المبيعات'
            )

    # 5. Create Activities
    print("Creating Activities...")
    act_types = list(ActivityType.objects.filter(is_active=True))

    activity_titles = [
        "متابعة هاتفية بخصوص الأسعار", "اجتماع في مقر الشركة لشرح تفاصيل المشروع",
        "إرسال عرض سعر مفصل عبر الواتساب", "زيارة موقع المشروع لمعاينة الوحدة",
        "متابعة بعد إرسال البروشور", "مكالمة تعريفية أولية", "دعوة لحضور فعالية إطلاق المرحلة الجديدة"
    ]
    activity_outcomes = [
        "مكالمة ممتازة والعميل مهتم جداً", "طلب تفاصيل إضافية عن أنظمة السداد",
        "تم تحديد موعد لزيارة الموقع", "لا يرد على الهاتف بعد عدة محاولات",
        "العميل متردد بخصوص موعد الاستلام", "يحتاج لمشاورة العائلة قبل اتخاذ القرار"
    ]

    for lead in leads:
        for _ in range(random.randint(1, 3)):
            is_completed = random.random() > 0.3
            days_offset = random.randint(-15, 15)
            sched = now + timedelta(days=days_offset, hours=random.randint(9, 17))
            
            if sched > now and random.random() > 0.1:
                is_completed = False

            act = Activity.objects.create(
                lead=lead,
                activity_type=random.choice(act_types),
                title=random.choice(activity_titles),
                description=fake.text(max_nb_chars=100) if random.random() > 0.5 else '',
                scheduled_at=sched,
                is_completed=is_completed,
                assigned_to=lead.assigned_to,
                created_by=lead.assigned_to,
            )
            if is_completed:
                act.completed_at = sched + timedelta(minutes=random.randint(10, 60))
                act.outcome = random.choice(activity_outcomes)
                act.save()

    # 6. Create Client Requests
    print("Creating Client Requests...")
    request_statuses = []
    for i, (name, name_ar, color) in enumerate([
        ('New', 'جديد', '#0d6efd'),
        ('Matched', 'تم المطابقة', '#28a745'),
        ('Viewing', 'في المعاينة', '#ffc107'),
        ('Closed', 'مغلق', '#6c757d')
    ]):
        rs, _ = RequestStatus.objects.get_or_create(name=name, defaults={'name_ar': name_ar, 'color': color, 'order': i})
        request_statuses.append(rs)

    request_descriptions = [
        "العميل يبحث عن شقة 3 غرف نوم قريبة من منطقة الخدمات.",
        "العميل يفضل دور أرضي بحديقة في كمبوند هادئ.",
        "مطلوب مكتب إداري بمساحة لا تقل عن 100 متر في موقع مميز.",
        "فيلا مستقلة جاهزة للسكن الفوري، الدفع كاش.",
        "محل تجاري واجهة على الشارع الرئيسي، ميزانية مفتوحة.",
        "شقة فندقية للاستثمار بغرض التأجير لاحقاً.",
    ]

    for lead in leads:
        if random.random() > 0.4:  # 60% of leads have requests
            ClientRequest.objects.create(
                lead=lead,
                description=random.choice(request_descriptions),
                preferred_unit_type=random.choice(unit_types),
                budget_min=random.randint(2000000, 5000000),
                budget_max=random.randint(5000000, 15000000),
                preferred_area_min=random.randint(80, 150),
                preferred_area_max=random.randint(150, 400),
                preferred_location=random.choice(['التجمع الخامس', 'زايد', 'أكتوبر', 'العاصمة الإدارية', 'الساحل الشمالي']),
                preferred_bedrooms=random.randint(2, 5),
                status=random.choice(request_statuses),
                created_by=lead.created_by,
                created_at=lead.created_at + timedelta(days=random.randint(1, 3)),
                updated_at=now
            )

    # 7. Create Payments
    print("Creating Payments...")
    payment_statuses = []
    for i, (name, name_ar, color) in enumerate([
        ('Pending', 'قيد الانتظار', '#ffc107'),
        ('Paid', 'مدفوع', '#28a745'),
        ('Overdue', 'متأخر', '#dc3545'),
        ('Cancelled', 'ملغي', '#6c757d')
    ]):
        ps, _ = PaymentStatus.objects.get_or_create(name=name, defaults={'name_ar': name_ar, 'color': color, 'order': i})
        payment_statuses.append(ps)

    payment_types = []
    for name, name_ar in [
        ('Downpayment', 'مقدم حجز'), ('Installment', 'قسط شهري'),
        ('Maintenance', 'وديعة صيانة'), ('Club', 'اشتراك النادي')
    ]:
        pt, _ = PaymentType.objects.get_or_create(name=name, defaults={'name_ar': name_ar})
        payment_types.append(pt)

    for lead in leads:
        # Generate payments primarily for Won or advanced stage leads
        if lead.current_stage.is_won or random.random() > 0.7:
            for _ in range(random.randint(1, 4)):
                amount = random.randint(50000, 500000)
                due_date = now.date() + timedelta(days=random.randint(-30, 90))
                
                # Logic for status
                if due_date < now.date() and random.random() > 0.3:
                    status = payment_statuses[1]  # Paid
                    paid_date = due_date - timedelta(days=random.randint(0, 5))
                elif due_date < now.date():
                    status = payment_statuses[2]  # Overdue
                    paid_date = None
                else:
                    status = payment_statuses[0]  # Pending
                    paid_date = None

                Payment.objects.create(
                    title=f"دفعة {random.choice(['رقم 1', 'رقم 2', 'حجز مبدئي', 'صيانة'])}",
                    lead=lead,
                    amount=amount,
                    payment_type=random.choice(payment_types),
                    payment_method=random.choice(['تحويل بنكي', 'شيك', 'كاش', 'كريدت كارد']),
                    due_date=due_date,
                    paid_date=paid_date,
                    status=status,
                    created_by=lead.assigned_to,
                    created_at=now - timedelta(days=random.randint(1, 30)),
                    updated_at=now
                )
    print("Done seeding legacy payments.")

    # ─── 10. Payment Plan Templates per Project ───────────────────────────────
    print("Creating Payment Plan Templates...")
    plan_templates = {}
    plan_configs = [
        {'name': '20% مقدم - 12 قسط ربع سنوي', 'name_ar': 'تقسيط 3 سنوات — 20% مقدم', 'down_pct': 20, 'num': 12, 'interval': 3},
        {'name': '30% مقدم - 8 أقساط ربع سنوي', 'name_ar': 'تقسيط سنتين — 30% مقدم', 'down_pct': 30, 'num': 8, 'interval': 3},
        {'name': '10% مقدم - 20 قسط ربع سنوي', 'name_ar': 'تقسيط 5 سنوات — 10% مقدم', 'down_pct': 10, 'num': 20, 'interval': 3},
    ]
    for project in projects:
        templates = []
        for cfg in plan_configs:
            tpl = PaymentPlanTemplate.objects.create(
                project=project,
                name=cfg['name'],
                name_ar=cfg['name_ar'],
                down_payment_type='percentage',
                down_payment_value=cfg['down_pct'],
                num_installments=cfg['num'],
                installment_interval_months=cfg['interval'],
            )
            templates.append(tpl)
        plan_templates[project.id] = templates
    print(f"Created {len(plan_configs) * len(projects)} payment plan templates.")

    # ─── 11. Invoices + Installments + Payments ────────────────────────────────
    print("Creating Invoices & Installments...")
    from dateutil.relativedelta import relativedelta
    from decimal import Decimal

    won_stage = Stage.objects.filter(is_won=True).first()
    sold_status = UnitStatus.objects.filter(name='Sold').first() or UnitStatus.objects.filter(name='Reserved').first()
    available_status = UnitStatus.objects.filter(name='Available').first()

    invoice_count = 0
    sold_leads = [l for l in leads if l.current_stage and l.current_stage.is_won]
    if not sold_leads:
        sold_leads = leads[:15]  # fallback

    # Pick up to 20 units to sell
    available_units = list(Unit.objects.filter(status=available_status, is_active=True)[:20])
    
    for i, unit in enumerate(available_units):
        if i >= len(sold_leads):
            break
        lead = sold_leads[i]
        project = unit.project
        templates = plan_templates.get(project.id, [])
        if not templates:
            continue

        plan = random.choice(templates)
        price = unit.price
        discount_val = random.choice([0, 0, 0, 5, 10])  # Most without discount
        discount_amount = price * Decimal(str(discount_val)) / Decimal('100')
        total = price - discount_amount

        invoice = Invoice.objects.create(
            invoice_number=Invoice.generate_invoice_number(),
            lead=lead,
            unit=unit,
            unit_price=price,
            discount_type='percentage' if discount_val > 0 else 'fixed',
            discount_value=discount_val if discount_val > 0 else 0,
            total_amount=total,
            paid_amount=0,
            payment_plan=plan,
            status='active',
            created_by=lead.assigned_to,
        )

        # Generate installments from template
        down_amount = plan.calculate_down_payment(total)
        remaining = total - down_amount

        # Down payment installment (always paid)
        down_paid_date = now.date() - timedelta(days=random.randint(30, 180))
        down_inst = Installment.objects.create(
            invoice=invoice, installment_number=0, label='مقدم حجز',
            amount=round(down_amount, 2), paid_amount=round(down_amount, 2),
            due_date=down_paid_date, status='paid', paid_date=down_paid_date,
            payment_method='تحويل بنكي',
        )
        InstallmentPayment.objects.create(
            installment=down_inst, amount=round(down_amount, 2),
            payment_method='تحويل بنكي', payment_date=down_paid_date,
            created_by=lead.assigned_to,
        )

        total_paid = down_amount
        inst_amount = remaining / plan.num_installments if plan.num_installments > 0 else remaining

        for j in range(1, plan.num_installments + 1):
            due = down_paid_date + relativedelta(months=plan.installment_interval_months * j)
            # Last installment gets remainder
            if j == plan.num_installments:
                amt = remaining - (inst_amount * (plan.num_installments - 1))
            else:
                amt = inst_amount
            amt = round(amt, 2)

            # Determine if paid based on due date
            if due < now.date():
                # Past due — 80% chance paid, 20% overdue
                if random.random() < 0.8:
                    paid_date = due + timedelta(days=random.randint(0, 5))
                    inst = Installment.objects.create(
                        invoice=invoice, installment_number=j, label=f'قسط {j}',
                        amount=amt, paid_amount=amt, due_date=due,
                        status='paid', paid_date=paid_date, payment_method='تحويل بنكي',
                    )
                    InstallmentPayment.objects.create(
                        installment=inst, amount=amt, payment_method='تحويل بنكي',
                        payment_date=paid_date, created_by=lead.assigned_to,
                    )
                    total_paid += Decimal(str(amt))
                else:
                    # Overdue — some partially paid
                    partial = round(float(amt) * random.choice([0, 0.3, 0.5]), 2)
                    status = 'partial' if partial > 0 else 'overdue'
                    inst = Installment.objects.create(
                        invoice=invoice, installment_number=j, label=f'قسط {j}',
                        amount=amt, paid_amount=partial, due_date=due, status=status,
                    )
                    if partial > 0:
                        InstallmentPayment.objects.create(
                            installment=inst, amount=partial, payment_method='كاش',
                            payment_date=due + timedelta(days=random.randint(5, 15)),
                            created_by=lead.assigned_to,
                        )
                        total_paid += Decimal(str(partial))
            else:
                # Future — pending
                Installment.objects.create(
                    invoice=invoice, installment_number=j, label=f'قسط {j}',
                    amount=amt, paid_amount=0, due_date=due, status='pending',
                )

        # Update invoice paid amount
        invoice.paid_amount = total_paid
        if total_paid >= total:
            invoice.status = 'completed'
        invoice.save(update_fields=['paid_amount', 'status'])

        # Mark unit as Sold
        if sold_status:
            unit.status = sold_status
            unit.save(update_fields=['status', 'updated_at'])

        invoice_count += 1

    print(f"Created {invoice_count} invoices with installments.")

    print("\nDone! Realistic Arabic demo data seeded successfully.")

if __name__ == '__main__':
    seed()
