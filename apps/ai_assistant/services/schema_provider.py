"""Schema Provider for AI Text-to-SQL Engine.
Generates an accurate, compact database schema representation of the CRM for LLM context.
"""
from django.db import connection


def get_crm_database_schema_context() -> str:
    """Returns the CRM schema description with column names, types, and descriptions."""
    
    db_engine = connection.vendor  # 'sqlite' or 'postgresql'
    
    schema_text = f"""
### DATABASE ENGINE: {db_engine.upper()} (Current Year: 2026)

### TABLES & RELATIONSHIPS:

1. `leads_lead` (العملاء المحتملين):
   - `id`: INTEGER PRIMARY KEY
   - `first_name`: VARCHAR (الاسم الأول)
   - `last_name`: VARCHAR (اسم العائلة)
   - `phone`: VARCHAR (رقم الهاتف)
   - `email`: VARCHAR
   - `status`: VARCHAR ('new'=جديد, 'contacted'=تم التواصل, 'interested'=مهتم, 'meeting'=اجتماع, 'site_visit'=معاينة, 'negotiation'=تفاوض, 'won'=تم البيع/فوز, 'lost'=خسارة, 'unqualified'=غير مؤهل)
   - `source`: VARCHAR (مصدر العميل: 'facebook', 'instagram', 'google', 'whatsapp', 'referral', 'campaign', 'direct', 'other')
   - `priority`: VARCHAR ('low', 'medium', 'high', 'urgent')
   - `budget`: DECIMAL (الميزانية المتاحة للعميل)
   - `assigned_to_id`: INTEGER (FOREIGN KEY -> auth_user.id - البائع المسؤول)
   - `deal_type`: VARCHAR ('primary'=شراء أول, 'resale'=إعادة بيع, 'rent'=إيجار)
   - `property_type`: VARCHAR ('apartment'=شقة, 'villa'=فيلا, 'duplex'=دوبلكس, 'commercial'=تجاري, 'administrative'=إداري, 'medical'=طبي, 'land'=أرض)
   - `created_at`: TIMESTAMP (تاريخ الإنشاء)
   - `updated_at`: TIMESTAMP (تاريخ آخر تعديل)

2. `projects_project` (المشاريع العقارية):
   - `id`: INTEGER PRIMARY KEY
   - `name`: VARCHAR (اسم المشروع)
   - `location`: VARCHAR (الموقع / المنطقة)
   - `developer_name`: VARCHAR (اسم المطور العقاري)
   - `status`: VARCHAR ('planned', 'under_construction', 'completed', 'delivered')
   - `total_units`: INTEGER (إجمالي عدد الوحدات)
   - `delivery_date`: DATE (تاريخ الاستلام)

3. `projects_unit` (الوحدات العقارية):
   - `id`: INTEGER PRIMARY KEY
   - `project_id`: INTEGER (FOREIGN KEY -> projects_project.id)
   - `unit_number`: VARCHAR (رقم الوحدة)
   - `unit_type`: VARCHAR ('apartment', 'villa', 'duplex', 'commercial', 'administrative', 'medical', 'chalet', 'studio')
   - `status`: VARCHAR ('available'=متاحة, 'reserved'=محجوزة, 'sold'=تم بيعها)
   - `price`: DECIMAL (سعر الوحدة)
   - `area`: DECIMAL (المساحة بالمتر المربع)
   - `floor`: VARCHAR (الدور)
   - `bedrooms`: INTEGER (عدد الغرف)
   - `bathrooms`: INTEGER (عدد الحمامات)

4. `payments_invoice` (العقود / المبيعات الرسمية):
   - `id`: INTEGER PRIMARY KEY
   - `invoice_number`: VARCHAR (رقم العقد/الفاتورة)
   - `lead_id`: INTEGER (FOREIGN KEY -> leads_lead.id - العميل المشتري)
   - `unit_id`: INTEGER (FOREIGN KEY -> projects_unit.id - الوحدة المباعة)
   - `contract_date`: DATE (تاريخ العقد)
   - `unit_price`: DECIMAL (سعر الوحدة الإجمالي)
   - `total_amount`: DECIMAL (إجمالي قيمة العقد بعد الرسوم)
   - `paid_amount`: DECIMAL (إجمالي المبلغ المسدد بالفعل)
   - `status`: VARCHAR ('active'=ساري, 'completed'=مكتمل ومسدد, 'cancelled'=ملغي)
   - `created_at`: TIMESTAMP

5. `payments_installment` (أقساط العقود):
   - `id`: INTEGER PRIMARY KEY
   - `invoice_id`: INTEGER (FOREIGN KEY -> payments_invoice.id)
   - `title`: VARCHAR (اسم الدفعة: 'دفعة مقدمة', 'قسط ربع سنوي', إلخ)
   - `due_date`: DATE (تاريخ استحقاق القسط)
   - `amount`: DECIMAL (قيمة القسط)
   - `paid_amount`: DECIMAL (المسدد من القسط)
   - `status`: VARCHAR ('pending'=قيد الانتظار, 'partial'=سداد جزئي, 'paid'=مسدد بالكامل, 'overdue'=متأخر)
   - `paid_at`: TIMESTAMP (تاريخ السداد الفعلي)

6. `cheques_cheque` (الشيكات البنكية):
   - `id`: INTEGER PRIMARY KEY
   - `invoice_id`: INTEGER (FOREIGN KEY -> payments_invoice.id)
   - `cheque_number`: VARCHAR (رقم الشيك)
   - `bank_name`: VARCHAR (اسم البنك)
   - `amount`: DECIMAL (مبلغ الشيك)
   - `due_date`: DATE (تاريخ استحقاق الشيك)
   - `status`: VARCHAR ('under_collection'=تحت التحصيل, 'collected'=تم التحصيل, 'bounced'=مرتد/مرفوض, 'cancelled'=ملغي)

7. `commissions_commission` (عمولات المبيعات والبروكرز):
   - `id`: INTEGER PRIMARY KEY
   - `invoice_id`: INTEGER (FOREIGN KEY -> payments_invoice.id)
   - `agent_id`: INTEGER (FOREIGN KEY -> auth_user.id - بائع الشركة)
   - `broker_id`: INTEGER (FOREIGN KEY -> brokers_broker.id - البروكر الخارجي)
   - `commission_amount`: DECIMAL (قيمة العمولة)
   - `status`: VARCHAR ('pending'=معلقة, 'approved'=معتمدة, 'paid'=مصروفة)

8. `activities_activity` (أنشطة وتواصل البائعين مع العملاء):
   - `id`: INTEGER PRIMARY KEY
   - `lead_id`: INTEGER (FOREIGN KEY -> leads_lead.id)
   - `user_id`: INTEGER (FOREIGN KEY -> auth_user.id - الموظف الذي قام بالنشاط)
   - `activity_type`: VARCHAR ('call'=مكالمة, 'meeting'=اجتماع, 'site_visit'=معاينة, 'whatsapp'=واتساب, 'email'=بريد, 'note'=ملاحظة)
   - `status`: VARCHAR ('scheduled'=مجدول, 'completed'=تم إنجازه, 'cancelled'=ملغي)
   - `scheduled_at`: TIMESTAMP (الموعد المجدول)
   - `completed_at`: TIMESTAMP (تاريخ الإنجاز)
   - `notes`: TEXT (ملاحظات النشاط)

9. `auth_user` (فريق العمل والموظفين):
   - `id`: INTEGER PRIMARY KEY
   - `username`: VARCHAR
   - `first_name`: VARCHAR (الاسم الأول)
   - `last_name`: VARCHAR (اسم العائلة)
   - `email`: VARCHAR
   - `is_active`: BOOLEAN (هل الحساب نشط)

### RULES FOR SQL GENERATION:
1. ONLY return standard, valid SQL queries using `SELECT`.
2. NEVER use `DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `CREATE`, `TRUNCATE`, or any modifying keywords.
3. For names, use `COALESCE(auth_user.first_name || ' ' || auth_user.last_name, auth_user.username)` or similar concatenation.
4. When comparing statuses, use the exact lowercase values defined in the schema above.
5. Always format currencies and large numbers cleanly.
6. Order results logically (e.g. `ORDER BY total_amount DESC` or `ORDER BY created_at DESC`).
7. Always append `LIMIT 50` or `LIMIT 100` if the query could return many rows.
"""
    return schema_text.strip()
