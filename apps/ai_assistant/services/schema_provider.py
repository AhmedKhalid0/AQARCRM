"""Schema Provider for AI Text-to-SQL Engine.
Generates a token-optimized English database schema context for LLM prompt efficiency.
"""
from django.db import connection
from django.utils import timezone


def get_crm_database_schema_context() -> str:
    """Returns concise, token-optimized English CRM schema description for LLM."""
    db_engine = connection.vendor.upper()  # 'SQLITE' or 'POSTGRESQL'
    now = timezone.now()
    cur_date = now.strftime('%Y-%m-%d')
    cur_month = now.strftime('%Y-%m')
    cur_year = now.strftime('%Y')

    return f"""### DB: {db_engine} | Date: {cur_date} | Month: {cur_month} | Year: {cur_year}

### CORE RULES:
1. Read-only SELECT queries only. No DDL/DML.
2. Month filter: strftime('%Y-%m', col)='{cur_month}'. Year filter: strftime('%Y', col)='{cur_year}'.
3. Valid sales: payments_invoice.status IN ('active', 'completed').
4. Available units: projects_unitstatus.name='Available' OR projects_unitstatus.name_ar='متاح'.
5. Agent name: COALESCE(auth_user.first_name || ' ' || auth_user.last_name, auth_user.username).
6. Approximate budget/price queries (e.g. "11M", "11 مليون تقريباً"): DO NOT use equality. Use `ORDER BY ABS(total_amount - X) ASC LIMIT 3`.
7. Entity IDs for deep-linking: ALWAYS SELECT numeric primary keys with explicit aliases: `l.id AS lead_id, i.id AS invoice_id, p.id AS project_id, u.id AS unit_id` whenever querying leads, contracts, projects, or units.
8. Always append `LIMIT 50` unless aggregate.
9. Contracts of a Person / Salesperson / Agent: When asked about contracts of a person (e.g. "عقود ياسمين خالد", "صفقات أحمد محمود"), JOIN leads_lead l ON i.lead_id = l.id LEFT JOIN auth_user u ON l.assigned_to_id = u.id (or u.id = i.created_by_id) and filter WHERE (u.first_name || ' ' || u.last_name LIKE '%name%' OR u.username LIKE '%name%' OR l.full_name LIKE '%name%').
10. Latest/Last Contract: ORDER BY i.contract_date DESC, i.id DESC LIMIT 1.
11. Sales ranking & Agent aggregation: When grouping by agent/salesperson, ALWAYS SELECT `COUNT(i.id) AS deals_count, COALESCE(SUM(i.total_amount), 0) AS total_sales`.
12. Follow-up Context: If previous conversation messages discussed salespersons/agents (e.g. ranking or names), and the user asks 'عقود X' or 'تفاصيل X', identify X as the salesperson from context and match u.first_name/last_name.
13. Pipeline Bottleneck & Funnel: When asked about stage distribution or bottlenecks: `SELECT ps.name_ar AS stage_name, COUNT(l.id) AS leads_count FROM leads_lead l JOIN pipeline_stage ps ON l.current_stage_id = ps.id WHERE l.is_active=1 GROUP BY ps.id, ps.name_ar ORDER BY ps.id ASC`.
14. Cashflow & Expected Collections: When asked about upcoming collections, query `payments_installment` with `due_date >= '{cur_date}' AND status IN ('pending', 'partial', 'overdue')`.
15. Stagnant Inventory & Units: When asked about stagnant/unsold inventory: `WHERE projects_unitstatus.name='Available' OR projects_unitstatus.name_ar='متاح'`.

### TABLES & COLUMNS:
- projects_unit: id, project_id(FK->projects_project.id), unit_number, unit_type_id(FK->projects_unittype.id), status_id(FK->projects_unitstatus.id), price, area, floor, building, bedrooms, bathrooms, is_active, is_resale
- projects_unittype: id, name, name_ar ('شقة', 'فيلا', 'دوبلكس', 'تجاري', 'إداري', 'شاليه', 'استوديو')
- projects_unitstatus: id, name ('Available', 'Reserved', 'Sold'), name_ar ('متاح', 'محجوز', 'تم البيع')
- projects_project: id, name, location, developer, is_own_project, is_active
- leads_lead: id, full_name, phone, email, assigned_to_id(FK->auth_user.id), current_stage_id(FK->pipeline_stage.id), source_id(FK->leads_leadsource.id), budget_min, budget_max, preferred_project_id, preferred_unit_type_id, is_active, created_at
- pipeline_stage: id, name ('new', 'contacted', 'interested', 'meeting', 'site_visit', 'negotiation', 'contract_sent', 'closed_won', 'closed_lost'), name_ar, is_won, is_lost
- leads_leadsource: id, name ('facebook', 'instagram', 'google', 'whatsapp', 'referral', 'campaign', 'direct', 'broker'), name_ar
- payments_invoice: id, invoice_number, lead_id(FK->leads_lead.id), unit_id(FK->projects_unit.id), contract_date, unit_price, total_amount, paid_amount, status ('active', 'completed', 'cancelled'), created_by_id(FK->auth_user.id), created_at
- payments_installment: id, invoice_id(FK->payments_invoice.id), title, due_date, amount, paid_amount, status ('pending', 'partial', 'paid', 'overdue'), paid_at
- cheques_cheque: id, invoice_id(FK->payments_invoice.id), cheque_number, bank_name, amount, due_date, status ('under_collection', 'collected', 'bounced', 'cancelled')
- commissions_dealcommission: id, invoice_id(FK->payments_invoice.id), agent_id(FK->auth_user.id), deal_amount, total_commission, status ('pending', 'approved', 'paid')
- activities_activity: id, lead_id(FK->leads_lead.id), assigned_to_id(FK->auth_user.id), activity_type_id(FK->activities_activitytype.id), title, description, scheduled_at, completed_at, is_completed
- activities_activitytype: id, name ('call', 'meeting', 'site_visit', 'whatsapp', 'email', 'note'), name_ar
- auth_user: id, username, first_name, last_name, email, is_active
""".strip()
