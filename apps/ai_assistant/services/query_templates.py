"""Deterministic Query Templates Engine for AQAR CRM AI Assistant.
Provides zero-latency, pre-compiled SQL queries and human analytical synthesizers
for frequent executive business questions without consuming LLM API calls.
"""
import re
from typing import Dict, Any, Optional
from django.utils import timezone


def normalize_arabic(text: str) -> str:
    """Normalizes Arabic text by stripping diacritics and unifying letters."""
    if not text:
        return ""
    text = text.lower().strip()
    text = re.sub(r'[\u064B-\u065F\u0670]', '', text)  # Tashkeel
    text = re.sub(r'[إأآا]', 'ا', text)
    text = re.sub(r'[ة]', 'ه', text)
    text = re.sub(r'[ى]', 'ي', text)
    text = re.sub(r'[؟\?\.,!:]', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def match_query_template(question: str) -> Optional[Dict[str, Any]]:
    """
    Inspects user question and returns a pre-compiled query template if a match is found.
    Returns None if the question requires live LLM generation.
    """
    normalized = normalize_arabic(question)
    now = timezone.now()
    current_date = now.strftime('%Y-%m-%d')
    current_month = now.strftime('%Y-%m')
    current_year = now.strftime('%Y')

    # ── 1. Units Available by Type (الوحدات المتاحة للبيع وتوزيعها) ──
    if (
        ('وحدات' in normalized or 'الوحدات' in normalized or 'وحده' in normalized) and
        ('متاح' in normalized or 'متوفره' in normalized or 'متبقي' in normalized or 'مخزون' in normalized)
    ):
        return {
            "template_id": "units_available_by_type",
            "needs_sql": True,
            "sql": """
                SELECT 
                    COALESCE(ut.name_ar, ut.name, 'غير محدد') AS unit_type,
                    COUNT(u.id) AS available_count,
                    COALESCE(SUM(u.price), 0) AS total_inventory_value
                FROM projects_unit u
                JOIN projects_unitstatus s ON u.status_id = s.id
                LEFT JOIN projects_unittype ut ON u.unit_type_id = ut.id
                WHERE LOWER(s.name) = 'available' AND u.is_active = 1
                GROUP BY unit_type
                ORDER BY available_count DESC
            """.strip(),
            "chart_type": "bar",
            "chart_title": "توزيع الوحدات المتاحة للبيع حسب النوع",
            "chart_label_col": "unit_type",
            "chart_value_col": "available_count",
            "synthesizer": _synthesize_available_units
        }

    # ── 2. Top Salesperson This Month (أعلى البائعين مبيعاً وإغلاقاً هذا الشهر) ──
    if (
        ('بائع' in normalized or 'مندوب' in normalized or 'مسؤول' in normalized or 'سيلز' in normalized or 'توب' in normalized) and
        ('اغلاق' in normalized or 'مبيعات' in normalized or 'صفقات' in normalized or 'عقود' in normalized) and
        ('شهر' in normalized or 'الشهر' in normalized)
    ):
        return {
            "template_id": "top_salespersons_month",
            "needs_sql": True,
            "sql": f"""
                SELECT 
                    COALESCE(u.first_name || ' ' || u.last_name, u.username) AS salesperson_name,
                    COUNT(i.id) AS deals_count,
                    COALESCE(SUM(i.total_amount), 0) AS total_sales_volume
                FROM payments_invoice i
                JOIN leads_lead l ON i.lead_id = l.id
                JOIN auth_user u ON l.assigned_to_id = u.id
                WHERE i.status IN ('active', 'completed')
                  AND strftime('%Y-%m', i.contract_date) = '{current_month}'
                GROUP BY u.id, salesperson_name
                ORDER BY deals_count DESC, total_sales_volume DESC
                LIMIT 10
            """.strip(),
            "chart_type": "bar",
            "chart_title": "أعلى البائعين مبيعاً خلال هذا الشهر",
            "chart_label_col": "salesperson_name",
            "chart_value_col": "deals_count",
            "synthesizer": _synthesize_top_salespersons
        }

    # ── 3. Total Sales & Revenue This Year (إجمالي المبيعات والعقود هذا العام) ──
    if (
        ('اجمالي' in normalized or 'حجم' in normalized or 'كم' in normalized or 'مجموع' in normalized) and
        ('مبيعات' in normalized or 'عقود' in normalized or 'تحصيلات' in normalized) and
        ('سنه' in normalized or 'عام' in normalized or 'سنوي' in normalized)
    ):
        return {
            "template_id": "total_sales_year",
            "needs_sql": True,
            "sql": f"""
                SELECT 
                    COUNT(i.id) AS total_contracts,
                    COALESCE(SUM(i.total_amount), 0) AS total_sales_volume,
                    COALESCE(SUM(i.paid_amount), 0) AS total_collected,
                    COALESCE(SUM(i.total_amount - i.paid_amount), 0) AS total_remaining
                FROM payments_invoice i
                WHERE i.status IN ('active', 'completed')
                  AND strftime('%Y', i.contract_date) = '{current_year}'
            """.strip(),
            "chart_type": "doughnut",
            "chart_title": f"حالة التحصيل لمبيعات عام {current_year}",
            "chart_label_col": "status",
            "chart_value_col": "amount",
            "synthesizer": _synthesize_yearly_sales
        }

    # ── 4. Overdue Installments (الأقساط المتأخرة المستحقة) ──
    if (
        ('اقساط' in normalized or 'قسط' in normalized or 'متاخر' in normalized or 'متاخرات' in normalized or 'تحصيل' in normalized) and
        ('متاخره' in normalized or 'مستحقه' in normalized or 'واجبه' in normalized or 'متاخر' in normalized)
    ):
        return {
            "template_id": "overdue_installments",
            "needs_sql": True,
            "sql": f"""
                SELECT 
                    inv.id AS invoice_id,
                    inv.invoice_number,
                    l.id AS lead_id,
                    COALESCE(l.full_name, 'عميل') AS client_name,
                    ins.title AS installment_title,
                    ins.amount AS installment_amount,
                    (ins.amount - ins.paid_amount) AS overdue_balance,
                    ins.due_date AS due_date,
                    COALESCE(u.first_name || ' ' || u.last_name, u.username) AS agent_name
                FROM payments_installment ins
                JOIN payments_invoice inv ON ins.invoice_id = inv.id
                JOIN leads_lead l ON inv.lead_id = l.id
                LEFT JOIN auth_user u ON l.assigned_to_id = u.id
                WHERE ins.status = 'overdue' OR (ins.status IN ('pending', 'partial') AND ins.due_date < '{current_date}')
                ORDER BY ins.due_date ASC
                LIMIT 20
            """.strip(),
            "chart_type": "bar",
            "chart_title": "أعلى المبالغ المستحقة المتأخرة",
            "chart_label_col": "client_name",
            "chart_value_col": "overdue_balance",
            "synthesizer": _synthesize_overdue_installments
        }

    # ── 5. Lead Sources Distribution (توزيع العملاء حسب المصدر) ──
    if (
        ('مصادر' in normalized or 'مصدر' in normalized or 'توزيع' in normalized) and
        ('عملاء' in normalized or 'عميل' in normalized or 'ليدز' in normalized or 'leads' in normalized)
    ):
        return {
            "template_id": "leads_by_source",
            "needs_sql": True,
            "sql": """
                SELECT 
                    COALESCE(s.name_ar, s.name, 'غير محدد') AS source_name,
                    COUNT(l.id) AS leads_count
                FROM leads_lead l
                LEFT JOIN leads_leadsource s ON l.source_id = s.id
                WHERE l.is_active = 1
                GROUP BY source_name
                ORDER BY leads_count DESC
            """.strip(),
            "chart_type": "pie",
            "chart_title": "توزيع العملاء المحتملين حسب المصدر",
            "chart_label_col": "source_name",
            "chart_value_col": "leads_count",
            "synthesizer": _synthesize_leads_by_source
        }

    # ── 6. Top Selling Projects (المشاريع الأعلى مبيعاً) ──
    if (
        ('مشاريع' in normalized or 'مشروع' in normalized or 'كمبوند' in normalized) and
        ('مبيعات' in normalized or 'اعلي' in normalized or 'اكثر' in normalized or 'بيع' in normalized)
    ):
        return {
            "template_id": "top_projects",
            "needs_sql": True,
            "sql": """
                SELECT 
                    p.id AS project_id,
                    p.name AS project_name,
                    COUNT(i.id) AS sold_units_count,
                    COALESCE(SUM(i.total_amount), 0) AS total_sales_amount
                FROM payments_invoice i
                JOIN projects_unit u ON i.unit_id = u.id
                JOIN projects_project p ON u.project_id = p.id
                WHERE i.status IN ('active', 'completed')
                GROUP BY p.id, p.name
                ORDER BY total_sales_amount DESC
                LIMIT 10
            """.strip(),
            "chart_type": "bar",
            "chart_title": "أعلى المشاريع العقارية تحقيقاً للمبيعات",
            "chart_label_col": "project_name",
            "chart_value_col": "total_sales_amount",
            "synthesizer": _synthesize_top_projects
        }

    # ── 7. Latest / Last Contract Details (تفاصيل آخر أو أحدث عقد مبيعات مسجل) ──
    if (
        ('اخر' in normalized or 'آخر' in normalized or 'احدث' in normalized or 'أحدث' in normalized) and
        ('عقد' in normalized or 'صفقه' in normalized or 'فاتوره' in normalized or 'بيعه' in normalized)
    ):
        return {
            "template_id": "latest_contract_details",
            "needs_sql": True,
            "sql": """
                SELECT 
                    i.id AS invoice_id,
                    i.invoice_number,
                    l.id AS lead_id,
                    l.full_name AS client_name,
                    l.phone,
                    p.id AS project_id,
                    p.name AS project_name,
                    un.id AS unit_id,
                    un.unit_number,
                    i.total_amount,
                    i.paid_amount,
                    (COALESCE(i.total_amount, 0) - COALESCE(i.paid_amount, 0)) AS remaining_amount,
                    i.status,
                    COALESCE(u.first_name || ' ' || u.last_name, u.username) AS seller_name,
                    i.contract_date
                FROM payments_invoice i
                JOIN leads_lead l ON i.lead_id = l.id
                LEFT JOIN projects_unit un ON i.unit_id = un.id
                LEFT JOIN projects_project p ON un.project_id = p.id
                LEFT JOIN auth_user u ON (l.assigned_to_id = u.id OR i.created_by_id = u.id)
                WHERE i.status IN ('active', 'completed')
                ORDER BY i.contract_date DESC, i.id DESC
                LIMIT 1
            """.strip(),
            "chart_type": None,
            "synthesizer": _synthesize_latest_contract
        }

    return None


# ══════════════════════════════════════════════════════════════════════════════
# HUMAN EXECUTIVE SYNTHESIZERS (Deterministic, Rich & Formatted)
# ══════════════════════════════════════════════════════════════════════════════

def _synthesize_available_units(data: list) -> str:
    if not data:
        return "لا توجد وحدات عقارية بحالة متاحة للبيع في قاعدة البيانات حالياً."
    
    total_units = sum(int(row.get('available_count', 0)) for row in data)
    total_val = sum(float(row.get('total_inventory_value', 0)) for row in data)
    
    lines = [
        f"يبلغ إجمالي الوحدات المتاحة للبيع حالياً **{total_units:,} وحدة** بقيمة مخزون إجمالية **{total_val:,.0f} ج.م**.\n",
        "**توزيع الوحدات المتاحة حسب النوع:**"
    ]
    for row in data:
        type_name = row.get('unit_type') or 'غير محدد'
        count = row.get('available_count', 0)
        val = float(row.get('total_inventory_value', 0))
        lines.append(f"• **{type_name}**: **{count:,} وحدة** (بقيمة {val:,.0f} ج.م)")
    
    return "\n".join(lines)


def _synthesize_top_salespersons(data: list) -> str:
    if not data:
        return "لم يتم تسجيل أي عقود أو صفقات بيع مغلقة خلال هذا الشهر حتى الآن."
    
    top = data[0]
    top_name = top.get('salesperson_name') or 'غير محدد'
    top_deals = top.get('deals_count', 0)
    top_sales = float(top.get('total_sales_volume', 0))
    
    lines = [
        f"البائع الأكثر إغلاقاً للصفقات هذا الشهر هو **{top_name}**، بإجمالي **{top_deals:,} صفقات** وقيمة مبيعات بلغت **{top_sales:,.0f} ج.م**.\n",
        "**ترتيب باقي البائعين هذا الشهر:**"
    ]
    for row in data[1:]:
        name = row.get('salesperson_name')
        deals = row.get('deals_count', 0)
        sales = float(row.get('total_sales_volume', 0))
        lines.append(f"• **{name}**: **{deals:,} صفقات** (بقيمة {sales:,.0f} ج.م)")
    
    return "\n".join(lines)


def _synthesize_yearly_sales(data: list) -> str:
    if not data:
        return "لا توجد عقود مبيعات مسجلة لهذا العام حتى الآن."
    
    row = data[0]
    total_deals = row.get('total_contracts', 0)
    total_sales = float(row.get('total_sales_volume', 0))
    total_paid = float(row.get('total_collected', 0))
    total_rem = float(row.get('total_remaining', 0))
    
    collection_rate = round((total_paid / total_sales * 100), 1) if total_sales > 0 else 0
    
    lines = [
        f"إجمالي مبيعات العام الحالي بلغت **{total_sales:,.0f} ج.م** من خلال **{total_deals:,} عقد بيع** معتمد.\n",
        f"• **المبالغ المحصلة فعلياً**: **{total_paid:,.0f} ج.م** (نسبة تحصيل: **{collection_rate}%**)",
        f"• **الأرصدة المتبقية قيد الأقساط**: **{total_rem:,.0f} ج.م**"
    ]
    return "\n".join(lines)


def _synthesize_overdue_installments(data: list) -> str:
    if not data:
        return "🎉 **ممتاز!** لا توجد أي أقساط متأخرة مستحقة للتحصيل حالياً، وجميع الدفعات مسددة في مواعيدها."
    
    total_overdue = sum(float(r.get('overdue_balance', 0)) for r in data)
    lines = [
        f"يوجد حالياً **{len(data):,} قسط متأخر** بإجمالي مبالغ مستحقة قدرها **{total_overdue:,.0f} ج.م**.\n",
        "**أبرز الأقساط المتأخرة المطلوبة للتحصيل:**"
    ]
    for r in data[:6]:
        client = r.get('client_name')
        lead_id = r.get('lead_id')
        inv_id = r.get('invoice_id')
        inv_num = r.get('invoice_number') or f"CON-{inv_id}"
        bal = float(r.get('overdue_balance', 0))
        due = r.get('due_date')
        agent = r.get('agent_name') or 'غير معين'
        
        client_link = f"[{client}](/leads/{lead_id}/)" if lead_id else f"**{client}**"
        contract_link = f"[{inv_num}](/contracts/{inv_id}/)" if inv_id else f"**{inv_num}**"
        lines.append(f"• العميل {client_link}: مبلغ **{bal:,.0f} ج.م** (عقد: {contract_link} | استحقاق: {due} | المسؤول: {agent})")
    
    return "\n".join(lines)


def _synthesize_leads_by_source(data: list) -> str:
    if not data:
        return "لا توجد بيانات عملاء محتملين مسجلة في النظام حالياً."
    
    total_leads = sum(int(r.get('leads_count', 0)) for r in data)
    lines = [
        f"إجمالي العملاء المحتملين المسجلين في النظام هو **{total_leads:,} عميل**.\n",
        "**التوزيع حسب القنوات ومصادر التسويق:**"
    ]
    for r in data:
        src = r.get('source_name')
        cnt = int(r.get('leads_count', 0))
        pct = round((cnt / total_leads * 100), 1) if total_leads > 0 else 0
        lines.append(f"• **{src}**: **{cnt:,} عميل** ({pct}%)")
    
    return "\n".join(lines)


def _synthesize_top_projects(data: list) -> str:
    if not data:
        return "لا توجد مبيعات مسجلة في المشاريع العقارية حتى الآن."
    
    top = data[0]
    top_p_id = top.get('project_id')
    top_p_name = top.get('project_name')
    top_link = f"[{top_p_name}](/projects/{top_p_id}/)" if top_p_id else f"**{top_p_name}**"
    
    lines = [
        f"المشروع العقاري الأكثر مبيعاً هو {top_link} بإجمالي مبيعات **{float(top.get('total_sales_amount', 0)):,.0f} ج.م** وعدد **{top.get('sold_units_count', 0):,} وحدة** مباعة.\n",
        "**ترتيب المشاريع حسب حجم المبيعات:**"
    ]
    for r in data[1:]:
        p_id = r.get('project_id')
        p_name = r.get('project_name')
        p_link = f"[{p_name}](/projects/{p_id}/)" if p_id else f"**{p_name}**"
        u_cnt = r.get('sold_units_count', 0)
        s_val = float(r.get('total_sales_amount', 0))
        lines.append(f"• {p_link}: **{u_cnt:,} وحدة** (بإجمالي {s_val:,.0f} ج.م)")
    
    return "\n".join(lines)


def _synthesize_client_or_contract_lookup(data: list) -> str:
    if not data:
        return "لم يتم العثور على أي عميل أو عقد مطابق للاسم المدخل في سجلات النظام."
    
    first = data[0]
    client = first.get('client_name') or 'العميل'
    lead_id = first.get('lead_id')
    client_link = f"[{client}](/leads/{lead_id}/)" if lead_id else f"**{client}**"
    phone = first.get('phone') or ''
    phone_txt = f" (📞 {phone})" if phone else ""
    seller = first.get('seller_name') or 'غير محدد'
    
    if first.get('invoice_number') or first.get('total_amount'):
        inv_id = first.get('invoice_id')
        inv_num = first.get('invoice_number') or (f"CON-{inv_id}" if inv_id else "العقد")
        inv_link = f"[{inv_num}](/contracts/{inv_id}/)" if inv_id else f"**{inv_num}**"
        proj = first.get('project_name') or ''
        unit = first.get('unit_number') or ''
        total = float(first.get('total_amount') or 0)
        paid = float(first.get('paid_amount') or 0)
        rem = float(first.get('remaining_amount') or (total - paid))
        paid_pct = (paid / total * 100) if total > 0 else 0
        c_date = first.get('contract_date') or ''
        status = str(first.get('status') or 'active').lower()
        status_ar = {'active': 'ساري ونشط 🟢', 'completed': 'مكتمل ومسدد بالكامل ✅', 'draft': 'مسودة 📝', 'cancelled': 'ملغي ❌'}.get(status, status)

        lines = [
            "بناءً على سجلات النظام، تفاصيل العميل والعقد كالتالي:\n",
            f"• 👤 **البائع المسؤول**: **{seller}**",
            f"• 📄 **رقم العقد**: {inv_link}",
            f"• 🤝 **العميل**: {client_link}{phone_txt}",
        ]
        if proj or unit:
            loc = f"مشروع **{proj}**" if proj else ""
            if unit:
                loc += f" (وحدة رقم **{unit}**)" if loc else f"وحدة رقم **{unit}**"
            lines.append(f"• 🏢 **الوحدة والمشروع**: {loc}")
        if total > 0:
            lines.append(f"• 💰 **القيمة الإجمالية للعقد**: **{total:,.2f} ج.م**")
        if paid > 0 or rem > 0:
            lines.append(f"• 💵 **المبلغ المسدد**: **{paid:,.2f} ج.م** ({paid_pct:.1f}%)")
            lines.append(f"• ⏳ **المتبقي غير المحصل**: **{rem:,.2f} ج.م**")
        if c_date:
            lines.append(f"• 📅 **تاريخ التعاقد**: {c_date}")
        lines.append(f"• 📌 **حالة العقد**: {status_ar}")
        return "\n".join(lines)
    else:
        return f"بيانات العميل: {client_link}{phone_txt} | البائع المسؤول: **{seller}** (لا توجد عقود مسجلة بعد)."


def _synthesize_latest_contract(data: list) -> str:
    if not data:
        return "لا توجد عقود مبيعات مسجلة في النظام حتى الآن."
    
    first = data[0]
    inv_id = first.get('invoice_id')
    inv_num = first.get('invoice_number') or (f"CON-{inv_id}" if inv_id else "العقد")
    inv_link = f"[{inv_num}](/contracts/{inv_id}/)" if inv_id else f"**{inv_num}**"
    client = first.get('client_name') or 'العميل'
    lead_id = first.get('lead_id')
    client_link = f"[{client}](/leads/{lead_id}/)" if lead_id else f"**{client}**"
    phone = first.get('phone') or ''
    phone_txt = f" (📞 {phone})" if phone else ""
    seller = first.get('seller_name') or 'غير محدد'
    proj = first.get('project_name') or ''
    unit = first.get('unit_number') or ''
    total = float(first.get('total_amount') or 0)
    paid = float(first.get('paid_amount') or 0)
    rem = float(first.get('remaining_amount') or (total - paid))
    paid_pct = (paid / total * 100) if total > 0 else 0
    c_date = first.get('contract_date') or ''
    status = str(first.get('status') or 'active').lower()
    status_ar = {'active': 'ساري ونشط 🟢', 'completed': 'مكتمل ومسدد بالكامل ✅', 'draft': 'مسودة 📝', 'cancelled': 'ملغي ❌'}.get(status, status)

    lines = [
        f"آخر عقد مبيعات مسجل في النظام هو العقد {inv_link}، وإليك تفاصيله بالكامل:\n",
        f"• 📄 **رقم العقد**: {inv_link}",
        f"• 🤝 **العميل**: {client_link}{phone_txt}",
        f"• 👤 **البائع المسؤول**: **{seller}**",
    ]
    if proj or unit:
        loc = f"مشروع **{proj}**" if proj else ""
        if unit:
            loc += f" (وحدة رقم **{unit}**)" if loc else f"وحدة رقم **{unit}**"
        lines.append(f"• 🏢 **الوحدة والمشروع**: {loc}")
    if total > 0:
        lines.append(f"• 💰 **القيمة الإجمالية للعقد**: **{total:,.2f} ج.م**")
    if paid > 0 or rem > 0:
        lines.append(f"• 💵 **المبلغ المسدد**: **{paid:,.2f} ج.م** ({paid_pct:.1f}%)")
        lines.append(f"• ⏳ **المتبقي غير المحصل**: **{rem:,.2f} ج.م**")
    if c_date:
        lines.append(f"• 📅 **تاريخ التعاقد**: {c_date}")
    lines.append(f"• 📌 **حالة العقد**: {status_ar}")
    return "\n".join(lines)

