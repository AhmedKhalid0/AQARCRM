# AQAR CRM - Database Design Document

**Version**: 1.0  
**Date**: 2026-08-09  
**Related**: [SRS](./02-SRS.md) | [Architecture](./03-ARCHITECTURE.md)

---

## 1. Entity Relationship Diagram (Full)

```mermaid
erDiagram
    %% ===== ACCOUNTS =====
    Role {
        int id PK
        string name UK
        string name_ar
        json permissions
        bool is_active
        datetime created_at
    }
    
    UserProfile {
        int id PK
        int user_id FK
        int role_id FK
        string phone
        string avatar
        int manager_id FK
        bool is_active
        datetime created_at
    }
    
    %% ===== PROJECTS =====
    Project {
        int id PK
        string name
        string location
        text description
        int project_type_id FK
        string developer
        bool is_own_project
        int total_units
        string logo
        bool is_active
        int created_by_id FK
        datetime created_at
        datetime updated_at
    }
    
    ProjectImage {
        int id PK
        int project_id FK
        string image
        string caption
        bool is_primary
        int order
    }
    
    UnitType {
        int id PK
        string name UK
        string name_ar
        bool is_active
    }
    
    UnitStatus {
        int id PK
        string name UK
        string name_ar
        string color
        bool is_active
        int order
    }
    
    Unit {
        int id PK
        int project_id FK
        string unit_number
        int unit_type_id FK
        int status_id FK
        decimal area
        decimal price
        int bedrooms
        int bathrooms
        string floor
        string view
        text description
        bool is_active
        datetime created_at
        datetime updated_at
    }
    
    %% ===== LEADS =====
    LeadSource {
        int id PK
        string name UK
        string name_ar
        bool is_active
    }
    
    Lead {
        int id PK
        string full_name
        string phone
        string phone_alt
        string email
        string national_id
        int nationality_id FK
        int assigned_to_id FK
        int current_stage_id FK
        int source_id FK
        decimal budget_min
        decimal budget_max
        int preferred_project_id FK
        int preferred_unit_type_id FK
        decimal preferred_area_min
        decimal preferred_area_max
        int preferred_bedrooms
        string preferred_location
        text notes
        bool is_active
        int created_by_id FK
        datetime created_at
        datetime updated_at
    }
    
    LeadInterest {
        int id PK
        int lead_id FK
        int unit_id FK
        int interest_level
        text notes
        int created_by_id FK
        datetime created_at
    }
    
    LeadDocument {
        int id PK
        int lead_id FK
        string file
        string file_name
        int document_type_id FK
        text notes
        int uploaded_by_id FK
        datetime uploaded_at
    }
    
    %% ===== PIPELINE =====
    Stage {
        int id PK
        string name
        string name_ar
        string color
        int order
        bool is_default
        bool is_won
        bool is_lost
        bool is_active
    }
    
    LeadStageHistory {
        int id PK
        int lead_id FK
        int from_stage_id FK
        int to_stage_id FK
        int changed_by_id FK
        text notes
        datetime changed_at
    }
    
    %% ===== ACTIVITIES =====
    ActivityType {
        int id PK
        string name
        string name_ar
        string icon
        string color
        bool is_active
    }
    
    Activity {
        int id PK
        int lead_id FK
        int activity_type_id FK
        string title
        text description
        datetime scheduled_at
        datetime completed_at
        bool is_completed
        text outcome
        int created_by_id FK
        int assigned_to_id FK
        int reminder_before
        datetime created_at
        datetime updated_at
    }
    
    %% ===== NOTIFICATIONS =====
    Notification {
        int id PK
        int user_id FK
        string notification_type
        string title
        text message
        string url
        bool is_read
        datetime created_at
    }
    
    %% ===== CLIENT REQUESTS =====
    ClientRequest {
        int id PK
        int lead_id FK
        int request_type_id FK
        text description
        decimal budget_min
        decimal budget_max
        decimal preferred_area_min
        decimal preferred_area_max
        string preferred_location
        int preferred_bedrooms
        string status
        text notes
        int created_by_id FK
        datetime created_at
        datetime updated_at
    }
    
    %% ===== PAYMENTS =====
    Payment {
        int id PK
        int lead_id FK
        int unit_id FK
        decimal amount
        int payment_type_id FK
        int payment_method_id FK
        date due_date
        date paid_date
        string status
        string receipt_number
        text notes
        int created_by_id FK
        datetime created_at
    }
    
    %% ===== SETTINGS =====
    DynamicChoice {
        int id PK
        string category UK
        string category_ar
        text description
        bool is_active
    }
    
    DynamicChoiceOption {
        int id PK
        int category_id FK
        string value
        string value_ar
        int order
        bool is_active
    }
    
    SystemSettings {
        int id PK
        string currency_code
        string currency_symbol
        string company_name
        string company_logo
        string default_language
        int items_per_page
        bool notification_enabled
    }
    
    %% ===== RELATIONSHIPS =====
    Role ||--o{ UserProfile : "has_role"
    UserProfile }o--|| UserProfile : "manager"
    
    Project ||--o{ ProjectImage : "has_images"
    Project ||--o{ Unit : "contains"
    
    UnitType ||--o{ Unit : "type"
    UnitStatus ||--o{ Unit : "status"
    
    Lead }o--|| LeadSource : "source"
    Lead }o--|| Stage : "current_stage"
    Lead ||--o{ LeadInterest : "interests"
    Lead ||--o{ LeadDocument : "documents"
    Lead ||--o{ Activity : "activities"
    Lead ||--o{ LeadStageHistory : "history"
    Lead ||--o{ ClientRequest : "requests"
    Lead ||--o{ Payment : "payments"
    
    LeadInterest }o--|| Unit : "interested_in"
    
    Stage ||--o{ LeadStageHistory : "transitions"
    
    ActivityType ||--o{ Activity : "type"
    
    DynamicChoice ||--o{ DynamicChoiceOption : "options"
    
    Unit ||--o{ Payment : "payments"
```

---

## 2. Database Index Strategy

### 2.1 Critical Indexes

```sql
-- Lead lookups (most frequent queries)
CREATE INDEX idx_lead_assigned_stage ON leads_lead (assigned_to_id, current_stage_id) WHERE is_active = true;
CREATE INDEX idx_lead_phone ON leads_lead (phone);
CREATE INDEX idx_lead_created ON leads_lead (created_at DESC);
CREATE INDEX idx_lead_source ON leads_lead (source_id);
CREATE INDEX idx_lead_search ON leads_lead (full_name, phone, email);

-- Unit filtering
CREATE INDEX idx_unit_project_status ON projects_unit (project_id, status_id) WHERE is_active = true;
CREATE INDEX idx_unit_price ON projects_unit (price);
CREATE INDEX idx_unit_type_status ON projects_unit (unit_type_id, status_id);
CREATE INDEX idx_unit_filter ON projects_unit (project_id, unit_type_id, status_id, price);

-- Activity scheduling
CREATE INDEX idx_activity_schedule ON activities_activity (assigned_to_id, scheduled_at) WHERE is_completed = false;
CREATE INDEX idx_activity_lead ON activities_activity (lead_id, created_at DESC);
CREATE INDEX idx_activity_reminder ON activities_activity (scheduled_at, reminder_before) WHERE is_completed = false AND reminder_before IS NOT NULL;

-- Notifications
CREATE INDEX idx_notification_user_unread ON notifications_notification (user_id, is_read, created_at DESC);

-- Stage history
CREATE INDEX idx_stage_history ON pipeline_leadstageshis (lead_id, changed_at DESC);

-- Audit log (django-auditlog creates its own, but add:)
CREATE INDEX idx_auditlog_actor ON auditlog_logentry (actor_id, timestamp DESC);
CREATE INDEX idx_auditlog_object ON auditlog_logentry (content_type_id, object_id);

-- Payments
CREATE INDEX idx_payment_status ON payments_payment (status, due_date);
CREATE INDEX idx_payment_lead ON payments_payment (lead_id);
```

### 2.2 Django Model Meta Indexes

```python
# Applied in each model's Meta class:

class Lead(models.Model):
    class Meta:
        indexes = [
            models.Index(fields=['assigned_to', 'current_stage'], 
                        condition=Q(is_active=True),
                        name='idx_lead_active_assigned'),
            models.Index(fields=['phone'], name='idx_lead_phone'),
            models.Index(fields=['-created_at'], name='idx_lead_created'),
        ]
        ordering = ['-created_at']

class Unit(models.Model):
    class Meta:
        indexes = [
            models.Index(fields=['project', 'status'],
                        condition=Q(is_active=True),
                        name='idx_unit_active_project'),
            models.Index(fields=['price'], name='idx_unit_price'),
        ]
        unique_together = [('project', 'unit_number')]
        ordering = ['unit_number']

class Activity(models.Model):
    class Meta:
        indexes = [
            models.Index(fields=['assigned_to', 'scheduled_at'],
                        condition=Q(is_completed=False),
                        name='idx_activity_pending'),
            models.Index(fields=['lead', '-created_at'],
                        name='idx_activity_lead_recent'),
        ]
        ordering = ['-scheduled_at']
```

---

## 3. Data Validation Rules

| Model | Field | Validation |
|-------|-------|-----------|
| Lead | phone | Regex: `^\\+?[0-9]{8,15}$` |
| Lead | email | Django EmailValidator |
| Lead | budget_max | Must be >= budget_min if both set |
| Lead | preferred_area_max | Must be >= preferred_area_min if both set |
| Unit | price | Must be > 0 |
| Unit | area | Must be > 0 |
| Unit | unit_number | Unique within project |
| Payment | amount | Must be > 0 |
| Payment | paid_date | Must be <= today if status is 'paid' |
| Stage | is_default | Only one stage can be default |
| UserProfile | avatar | Max 2MB, JPG/PNG only |
| ProjectImage | image | Max 10MB, JPG/PNG/WebP |
| LeadDocument | file | Max 20MB, PDF/DOC/DOCX/XLS/XLSX/JPG/PNG |

---

## 4. Seed Data (Initial Setup)

### 4.1 Default Roles
```python
INITIAL_ROLES = [
    {'name': 'admin', 'name_ar': 'مدير النظام', 'permissions': {'full_access': True}},
    {'name': 'sales_manager', 'name_ar': 'مدير المبيعات', 'permissions': {
        'view_all_leads': True, 'manage_leads': True, 'assign_leads': True,
        'view_reports': True, 'manage_projects': True, 'view_audit': True,
        'export_data': True,
    }},
    {'name': 'sales_agent', 'name_ar': 'بائع', 'permissions': {
        'view_own_leads': True, 'manage_own_leads': True,
        'view_own_reports': True, 'view_projects': True,
    }},
]
```

### 4.2 Default Pipeline Stages
```python
INITIAL_STAGES = [
    {'name': 'New', 'name_ar': 'جديد', 'color': '#6c757d', 'order': 1, 'is_default': True},
    {'name': 'Contacted', 'name_ar': 'تم التواصل', 'color': '#0dcaf0', 'order': 2},
    {'name': 'Site Visit', 'name_ar': 'زيارة موقع', 'color': '#0d6efd', 'order': 3},
    {'name': 'Negotiation', 'name_ar': 'تفاوض', 'color': '#ffc107', 'order': 4},
    {'name': 'Won', 'name_ar': 'تم البيع', 'color': '#198754', 'order': 5, 'is_won': True},
    {'name': 'Lost', 'name_ar': 'خسارة', 'color': '#dc3545', 'order': 6, 'is_lost': True},
]
```

### 4.3 Default Unit Types
```python
INITIAL_UNIT_TYPES = [
    {'name': 'Apartment', 'name_ar': 'شقة'},
    {'name': 'Villa', 'name_ar': 'فيلا'},
    {'name': 'Townhouse', 'name_ar': 'تاون هاوس'},
    {'name': 'Penthouse', 'name_ar': 'بنتهاوس'},
    {'name': 'Studio', 'name_ar': 'ستوديو'},
    {'name': 'Commercial Shop', 'name_ar': 'محل تجاري'},
    {'name': 'Office', 'name_ar': 'مكتب'},
    {'name': 'Land', 'name_ar': 'أرض'},
]
```

### 4.4 Default Unit Statuses
```python
INITIAL_UNIT_STATUSES = [
    {'name': 'Available', 'name_ar': 'متاح', 'color': '#198754', 'order': 1},
    {'name': 'Reserved', 'name_ar': 'محجوز', 'color': '#ffc107', 'order': 2},
    {'name': 'Sold', 'name_ar': 'مباع', 'color': '#dc3545', 'order': 3},
    {'name': 'Under Contract', 'name_ar': 'تحت العقد', 'color': '#0d6efd', 'order': 4},
]
```

### 4.5 Default Activity Types
```python
INITIAL_ACTIVITY_TYPES = [
    {'name': 'Phone Call', 'name_ar': 'اتصال هاتفي', 'icon': 'bi-telephone-fill', 'color': '#0d6efd'},
    {'name': 'Meeting', 'name_ar': 'اجتماع', 'icon': 'bi-people-fill', 'color': '#6f42c1'},
    {'name': 'Site Visit', 'name_ar': 'زيارة موقع', 'icon': 'bi-geo-alt-fill', 'color': '#198754'},
    {'name': 'WhatsApp', 'name_ar': 'واتساب', 'icon': 'bi-whatsapp', 'color': '#25d366'},
    {'name': 'Follow Up', 'name_ar': 'متابعة', 'icon': 'bi-arrow-repeat', 'color': '#fd7e14'},
    {'name': 'Price Offer', 'name_ar': 'عرض سعر', 'icon': 'bi-file-earmark-text-fill', 'color': '#dc3545'},
    {'name': 'Email', 'name_ar': 'بريد إلكتروني', 'icon': 'bi-envelope-fill', 'color': '#6c757d'},
]
```

### 4.6 Default Lead Sources
```python
INITIAL_LEAD_SOURCES = [
    {'name': 'Facebook', 'name_ar': 'فيسبوك'},
    {'name': 'Instagram', 'name_ar': 'إنستاجرام'},
    {'name': 'WhatsApp', 'name_ar': 'واتساب'},
    {'name': 'Walk-in', 'name_ar': 'زيارة مباشرة'},
    {'name': 'Referral', 'name_ar': 'إحالة'},
    {'name': 'Website', 'name_ar': 'موقع إلكتروني'},
    {'name': 'Phone', 'name_ar': 'اتصال هاتفي'},
    {'name': 'Exhibition', 'name_ar': 'معرض'},
    {'name': 'Google Ads', 'name_ar': 'إعلانات جوجل'},
    {'name': 'Other', 'name_ar': 'أخرى'},
]
```

---

## 5. Audit Trail Schema (django-auditlog)

The `django-auditlog` library automatically creates:

```
auditlog_logentry
├── id (PK)
├── content_type_id (FK → django_content_type)
├── object_pk (varchar - ID of the changed object)
├── object_repr (varchar - string representation)
├── action (int: 0=CREATE, 1=UPDATE, 2=DELETE)
├── changes (text/JSON - field changes)
├── actor_id (FK → auth_user, nullable)
├── remote_addr (inet - IP address)
├── timestamp (datetime)
├── additional_data (JSON, nullable)
└── serialized_data (JSON, nullable)
```

### 5.1 Changes Format Example
```json
{
  "current_stage": ["جديد (1)", "تم التواصل (2)"],
  "assigned_to": ["أحمد (3)", "سارة (5)"],
  "notes": ["", "عميل مهتم بالمشروع"]
}
```

### 5.2 Registration

```python
# In each app's apps.py → ready() method:
from auditlog.registry import auditlog

auditlog.register(Lead)
auditlog.register(Unit)
auditlog.register(Project)
auditlog.register(Activity)
auditlog.register(Payment)
auditlog.register(ClientRequest)
auditlog.register(UserProfile)
auditlog.register(Stage)
```

---

## 6. Migration Strategy

### 6.1 Initial Migration Order
1. `accounts` (Role, UserProfile)
2. `settings_app` (DynamicChoice, DynamicChoiceOption, SystemSettings)
3. `projects` (Project, ProjectImage, UnitType, UnitStatus, Unit)
4. `pipeline` (Stage, LeadStageHistory)
5. `leads` (LeadSource, Lead, LeadInterest, LeadDocument)
6. `activities` (ActivityType, Activity)
7. `notifications` (Notification)
8. `client_requests` (ClientRequest)
9. `payments` (Payment)
10. `audit` (custom entries if any)

### 6.2 Data Migration (Seed)
```python
# Create a management command: python manage.py seed_data
# This will populate all default data from Section 4
# Only runs if tables are empty (idempotent)
```
