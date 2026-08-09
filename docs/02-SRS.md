# AQAR CRM - Software Requirements Specification (SRS)

**Version**: 1.0  
**Date**: 2026-08-09  
**Status**: Approved  
**Document ID**: AQAR-SRS-001  
**Related**: [PRD](./01-PRD.md) | [Architecture](./03-ARCHITECTURE.md) | [Database Design](./04-DATABASE-DESIGN.md)

---

## 1. Introduction

### 1.1 Purpose
هذا المستند يحدد المتطلبات الوظيفية وغير الوظيفية لنظام AQAR CRM بشكل تفصيلي قابل للتنفيذ مباشرة من قبل المطورين.

### 1.2 Scope
نظام إدارة علاقات العملاء لشركة عقارات يشمل:
- إدارة المستخدمين والأدوار والصلاحيات
- إدارة المشاريع والوحدات العقارية
- إدارة العملاء المحتملين (Leads) ومراحل البيع
- التقويم والأنشطة والاجتماعات
- الإشعارات الفورية (WebSocket)
- التقارير والداشبوردات
- اقتراحات ذكية وطلبات العملاء
- نظام مدفوعات مبسط
- سجل تغييرات شامل (Audit Log)
- استيراد/تصدير بيانات
- واجهة ثنائية اللغة (عربي/إنجليزي)
- REST APIs لتطبيق الهاتف مستقبلاً

### 1.3 Technology Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| Backend Framework | Django | 5.1 |
| REST API | Django REST Framework | 3.15 |
| Real-time | Django Channels | 4.x |
| Frontend Rendering | Django Templates | - |
| Frontend Interactivity | HTMX | 2.x |
| Frontend Reactivity | Alpine.js | 3.x |
| CSS Framework | Bootstrap 5 RTL | 5.3 |
| Charts | Chart.js | 4.x |
| Calendar | FullCalendar | 6.x |
| Database (Dev) | SQLite | 3 |
| Database (Prod) | PostgreSQL | 16 |
| Audit Trail | django-auditlog | 3.x |
| WebSocket | Daphne / Channels | 4.x |
| Task Queue | Django-Q2 (optional) | - |

### 1.4 Conventions
- **[REQ-XXX]**: Requirement identifier
- **P0**: Must have | **P1**: Should have | **P2**: Nice to have
- **AR**: Arabic | **EN**: English

---

## 2. System Architecture Overview

```
┌──────────────────────────────────────────────────────────────┐
│                        Client Layer                          │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────┐  │
│  │ Web Browser  │  │ Mobile App   │  │ WebSocket Client   │  │
│  │ (HTMX +      │  │ (Future -    │  │ (Notifications)    │  │
│  │  Alpine.js)  │  │  REST API)   │  │                    │  │
│  └──────┬───────┘  └──────┬───────┘  └────────┬───────────┘  │
└─────────┼─────────────────┼───────────────────┼──────────────┘
          │                 │                   │
┌─────────▼─────────────────▼───────────────────▼──────────────┐
│                      Server Layer                            │
│  ┌─────────────────┐  ┌───────────────┐  ┌───────────────┐   │
│  │ Django Views     │  │ DRF API Views │  │ Channels       │   │
│  │ (Web Templates)  │  │ (REST /api/v1)│  │ (WebSocket)   │   │
│  └────────┬─────────┘  └───────┬───────┘  └───────┬───────┘   │
│           │                    │                   │           │
│  ┌────────▼────────────────────▼───────────────────▼────────┐ │
│  │                   Business Logic Layer                    │ │
│  │  Services │ Permissions │ Signals │ Audit │ Suggestions   │ │
│  └────────────────────────┬──────────────────────────────────┘ │
│                           │                                   │
│  ┌────────────────────────▼──────────────────────────────────┐ │
│  │                     Data Layer                            │ │
│  │  Django ORM │ Models │ Managers │ QuerySets               │ │
│  └────────────────────────┬──────────────────────────────────┘ │
└───────────────────────────┼──────────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────┐
│                    Storage Layer                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐    │
│  │ PostgreSQL    │  │ Redis        │  │ Media Storage    │    │
│  │ (Database)    │  │ (Channel     │  │ (Files/Images)   │    │
│  │               │  │  Layer +     │  │                  │    │
│  │               │  │  Cache)      │  │                  │    │
│  └──────────────┘  └──────────────┘  └──────────────────┘    │
└──────────────────────────────────────────────────────────────┘
```

---

## 3. Functional Requirements

### 3.1 Authentication & Authorization Module [accounts]

#### [REQ-AUTH-001] User Login (P0)
- **Input**: Username/Email + Password
- **Process**: Validate credentials, create session (web) or JWT token (API)
- **Output**: Redirect to dashboard (web) or return token (API)
- **Validation**:
  - Username/email required, non-empty
  - Password required, minimum 8 characters
  - Lock account after 5 failed attempts for 15 minutes
- **Error Handling**: Display clear error message for invalid credentials

#### [REQ-AUTH-002] User Logout (P0)
- **Process**: Destroy session/invalidate token
- **Output**: Redirect to login page

#### [REQ-AUTH-003] Role Management (P0)
- **CRUD** operations on roles
- **Fields**:
  - `name` (unique, string, max 50)
  - `name_ar` (string, max 50)
  - `permissions` (JSON object)
  - `is_active` (boolean)
- **Default Roles**: admin, sales_manager, sales_agent
- **Constraint**: Cannot delete role if users are assigned to it

#### [REQ-AUTH-004] User Management (P0)
- **CRUD** operations on users (Admin only)
- **Fields**:
  - `username` (unique, required)
  - `email` (unique, required)
  - `first_name`, `last_name` (required)
  - `role` (FK to Role, required)
  - `phone` (optional)
  - `avatar` (image, optional, max 2MB)
  - `manager` (FK to User, optional - for hierarchy)
  - `is_active` (boolean)
- **Validation**: Email format, phone format, unique constraints
- **Business Rule**: Deactivating user reassigns their leads (prompt admin)

#### [REQ-AUTH-005] Permission Enforcement (P0)
| Permission | Admin | Manager | Sales |
|-----------|-------|---------|-------|
| View all leads | ✅ | ✅ | ❌ (own only) |
| Create lead | ✅ | ✅ | ✅ |
| Edit any lead | ✅ | ✅ | ❌ (own only) |
| Delete lead | ✅ | ❌ | ❌ |
| View all reports | ✅ | ✅ | ❌ (own only) |
| Manage users | ✅ | ❌ | ❌ |
| Manage projects | ✅ | ✅ | ❌ (view only) |
| Manage settings | ✅ | ❌ | ❌ |
| Assign leads | ✅ | ✅ | ❌ |
| View audit log | ✅ | ✅ (own team) | ❌ |
| Manage stages | ✅ | ❌ | ❌ |
| Export data | ✅ | ✅ | ❌ |
| Import data | ✅ | ❌ | ❌ |

---

### 3.2 Projects Module [projects]

#### [REQ-PRJ-001] Project CRUD (P0)
- **Fields**:
  - `name` (string, max 200, required)
  - `location` (string, max 300, required)
  - `description` (text, optional)
  - `project_type` (FK to DynamicChoiceOption, required)
  - `developer` (string, max 200, optional - اسم المطور/الشركة)
  - `is_own_project` (boolean - مشروع شركتنا أم مطور خارجي)
  - `total_units` (positive integer, auto-calculated)
  - `logo` (image, optional, max 5MB)
  - `is_active` (boolean, default True)
  - `created_by` (FK to User, auto)
  - `created_at` (datetime, auto)
  - `updated_at` (datetime, auto)
- **Business Rules**:
  - Only Admin and Manager can create/edit projects
  - Sales can view projects only
  - `total_units` auto-updates when units are added/removed
  - Archiving project doesn't delete units

#### [REQ-PRJ-002] Project Images (P0)
- Multiple images per project
- **Fields**:
  - `project` (FK)
  - `image` (image file, max 10MB)
  - `caption` (string, optional)
  - `is_primary` (boolean)
  - `order` (integer)
- **Constraint**: Only one primary image per project

#### [REQ-PRJ-003] Unit CRUD (P0)
- **Fields**:
  - `project` (FK to Project, required)
  - `unit_number` (string, max 50, required, unique per project)
  - `unit_type` (FK to UnitType, required)
  - `status` (FK to UnitStatus, required)
  - `area` (decimal, 10,2, required - بالمتر المربع)
  - `price` (decimal, 12,2, required)
  - `bedrooms` (positive integer, default 0)
  - `bathrooms` (positive integer, default 0)
  - `floor` (string, max 20, optional)
  - `view` (string, max 100, optional - إطلالة)
  - `description` (text, optional)
  - `is_active` (boolean, default True)
  - `created_at`, `updated_at` (datetime, auto)
- **Validation**:
  - Price > 0
  - Area > 0
  - Unit number unique within same project
- **Business Rules**:
  - Status change triggers audit log
  - Cannot delete unit if linked to active lead (archive instead)

#### [REQ-PRJ-004] Unit Type Management (P0)
- **Fields**: `name`, `name_ar`, `is_active`
- **Examples**: شقة، فيلا، تاون هاوس، محل تجاري، أرض
- **Managed from**: Dashboard Settings

#### [REQ-PRJ-005] Unit Status Management (P0)
- **Fields**: `name`, `name_ar`, `color` (hex), `is_active`, `order`
- **Examples**: متاح (#28a745), محجوز (#ffc107), مباع (#dc3545)
- **Business Rule**: Status colors shown in UI badges

#### [REQ-PRJ-006] Unit Filtering (P0)
- Filter by: project, type, status, price range, area range, bedrooms, floor
- Search by: unit number
- Sort by: price, area, created_at
- Pagination: 25 per page (configurable)

---

### 3.3 Leads Module [leads]

#### [REQ-LEAD-001] Lead CRUD (P0)
- **Fields**:
  - `full_name` (string, max 200, required)
  - `phone` (string, max 20, required)
  - `phone_alt` (string, max 20, optional - هاتف بديل)
  - `email` (email, optional)
  - `national_id` (string, max 30, optional)
  - `nationality` (FK to DynamicChoiceOption, optional)
  - `assigned_to` (FK to User, required)
  - `current_stage` (FK to Stage, auto-set to default)
  - `source` (FK to LeadSource, optional)
  - `budget_min` (decimal, optional)
  - `budget_max` (decimal, optional)
  - `preferred_project` (FK to Project, optional)
  - `preferred_unit_type` (FK to UnitType, optional)
  - `preferred_area_min` (decimal, optional)
  - `preferred_area_max` (decimal, optional)
  - `preferred_bedrooms` (integer, optional)
  - `preferred_location` (string, optional)
  - `notes` (text, optional)
  - `is_active` (boolean, default True)
  - `created_by` (FK to User, auto)
  - `created_at`, `updated_at` (datetime, auto)
- **Validation**:
  - Phone number format validation
  - budget_max >= budget_min (if both provided)
  - preferred_area_max >= preferred_area_min (if both provided)
- **Business Rules**:
  - New lead auto-assigned to default stage
  - Creating lead triggers notification to assigned sales
  - Audit log entry on every change

#### [REQ-LEAD-002] Lead Source Management (P0)
- **Fields**: `name`, `name_ar`, `is_active`
- **Examples**: فيسبوك، إنستاجرام، واتساب، زيارة مباشرة، إحالة، موقع إلكتروني
- **Managed from**: Dashboard Settings

#### [REQ-LEAD-003] Lead Interest (P1)
- Track lead interest in specific units
- **Fields**:
  - `lead` (FK)
  - `unit` (FK)
  - `interest_level` (1-5)
  - `notes` (text)
  - `created_at` (datetime)
  - `created_by` (FK to User)

#### [REQ-LEAD-004] Lead Documents (P1)
- Upload files/documents per lead
- **Fields**:
  - `lead` (FK)
  - `file` (file, max 20MB)
  - `file_name` (string)
  - `document_type` (FK to DynamicChoiceOption - عقد، هوية، إيصال...)
  - `notes` (text, optional)
  - `uploaded_by` (FK to User)
  - `uploaded_at` (datetime)
- **Supported formats**: PDF, DOC, DOCX, XLS, XLSX, JPG, PNG
- **Security**: Files accessible only to assigned sales, manager, admin

#### [REQ-LEAD-005] Lead Assignment (P0)
- Admin/Manager can assign/reassign leads
- **Business Rules**:
  - Reassignment triggers notification to new sales
  - Previous sales loses access to lead
  - Audit log records assignment change

#### [REQ-LEAD-006] Lead Search & Filter (P0)
- Search by: name, phone, email
- Filter by: stage, source, assigned_to, date range, budget range
- Sort by: name, created_at, updated_at, stage
- Pagination: 25 per page

---

### 3.4 Sales Pipeline Module [pipeline]

#### [REQ-PIPE-001] Stage Management (P0)
- **Fields**:
  - `name` (string, max 100, required)
  - `name_ar` (string, max 100, required)
  - `color` (hex string, default '#0d6efd')
  - `order` (positive integer, for display order)
  - `is_default` (boolean - only one can be default)
  - `is_won` (boolean - marks as successful sale)
  - `is_lost` (boolean - marks as lost lead)
  - `is_active` (boolean)
- **Default Stages** (created on first setup):
  1. جديد (New) - default ✅
  2. تم التواصل (Contacted)
  3. زيارة موقع (Site Visit)
  4. تفاوض (Negotiation)
  5. تم البيع (Won) - is_won ✅
  6. خسارة (Lost) - is_lost ✅
- **Constraint**: Cannot delete stage with active leads (archive instead)

#### [REQ-PIPE-002] Kanban Board View (P0)
- Display all stages as columns
- Display leads as cards in their current stage column
- **Drag & Drop**: Move lead card between stages
  - Moving triggers stage change with audit
  - Optional notes on stage change
- **Card Display**: Lead name, phone, assigned sales, days in stage
- **Filter**: By assigned_to, source, date range
- **HTMX**: Partial page updates on drag & drop

#### [REQ-PIPE-003] Stage History (P0)
- **Fields**:
  - `lead` (FK)
  - `from_stage` (FK to Stage, nullable for initial)
  - `to_stage` (FK to Stage)
  - `changed_by` (FK to User)
  - `notes` (text, optional)
  - `changed_at` (datetime, auto)
- **Display**: Timeline view in lead detail page
- **Immutable**: Cannot edit or delete history entries

---

### 3.5 Activities Module [activities]

#### [REQ-ACT-001] Activity Type Management (P0)
- **Fields**: `name`, `name_ar`, `icon` (Bootstrap Icons class), `color` (hex), `is_active`
- **Default Types**: اتصال هاتفي، اجتماع، زيارة موقع، رسالة واتساب، متابعة، عرض سعر

#### [REQ-ACT-002] Activity CRUD (P0)
- **Fields**:
  - `lead` (FK, required)
  - `activity_type` (FK, required)
  - `title` (string, max 200, required)
  - `description` (text, optional)
  - `scheduled_at` (datetime, optional - for future activities)
  - `completed_at` (datetime, optional)
  - `is_completed` (boolean, default False)
  - `outcome` (text, optional - نتيجة النشاط)
  - `created_by` (FK to User, auto)
  - `assigned_to` (FK to User, optional)
  - `reminder_before` (integer, optional - minutes before alert)
  - `created_at`, `updated_at` (datetime, auto)
- **Business Rules**:
  - Scheduled activities show on calendar
  - Completing activity updates `completed_at` timestamp
  - Overdue activities highlighted in red

#### [REQ-ACT-003] Calendar View (P0)
- **Library**: FullCalendar.js
- **Views**: Month, Week, Day, Agenda
- **Display**: Activities color-coded by type
- **Interaction**:
  - Click date → Create new activity
  - Click event → View/Edit activity
  - Drag event → Reschedule
- **Filter**: By activity type, lead, date range
- **RTL**: Full RTL support

#### [REQ-ACT-004] Activity Reminders (P1)
- Server-side reminder check
- Send notification X minutes before scheduled_at
- WebSocket push to user's browser

---

### 3.6 Notifications Module [notifications]

#### [REQ-NOT-001] Notification Model (P1)
- **Fields**:
  - `user` (FK to User, required)
  - `notification_type` (string, choices)
  - `title` (string, max 200)
  - `message` (text)
  - `url` (string, optional - link to relevant page)
  - `is_read` (boolean, default False)
  - `created_at` (datetime, auto)
- **Types**:
  - `lead_assigned` - عميل جديد مُعيّن لك
  - `lead_reassigned` - تم نقل عميل منك/إليك
  - `stage_changed` - تغيير مرحلة عميل
  - `activity_reminder` - تذكير بنشاط قادم
  - `activity_assigned` - نشاط مُعيّن لك
  - `request_matched` - طلب عميل تم مطابقته مع وحدة
  - `payment_due` - دفعة مستحقة
  - `system` - إشعار نظام عام

#### [REQ-NOT-002] Real-time Delivery (P1)
- **Technology**: Django Channels WebSocket
- **Channel Layer**: Redis
- **Flow**:
  1. Event occurs (e.g., lead assigned)
  2. Signal creates Notification in DB
  3. Signal sends to WebSocket group for user
  4. Browser receives and shows toast + badge update
- **Fallback**: Polling every 30 seconds if WebSocket fails

#### [REQ-NOT-003] Notification UI (P1)
- Bell icon in navbar with unread count badge
- Dropdown showing latest 10 notifications
- "Mark all as read" button
- Click notification → navigate to URL
- Full notifications page with pagination

---

### 3.7 Reports Module [reports]

#### [REQ-REP-001] Sales Performance Report (P0)
- **Data per Sales Agent**:
  - Total leads assigned
  - Leads by stage
  - Conversion rate (won / total)
  - Activities count by type
  - Average time per stage
- **Filters**: Date range, sales agent
- **Visualization**: Bar charts, line charts
- **Access**: Admin sees all, Manager sees team, Sales sees own

#### [REQ-REP-002] Project Statistics (P0)
- **Data per Project**:
  - Total units
  - Units by status (available, reserved, sold)
  - Revenue (sold units × price)
  - Occupancy percentage
- **Visualization**: Doughnut charts, progress bars

#### [REQ-REP-003] Pipeline Statistics (P1)
- Leads count per stage
- Funnel visualization
- Stage-to-stage conversion rates
- Average time in each stage
- Lost lead reasons analysis

#### [REQ-REP-004] Export Reports (P1)
- Export to Excel (.xlsx)
- Export to PDF (basic)
- Include charts as images in PDF
- Date range selection

---

### 3.8 Audit Log Module [audit]

#### [REQ-AUD-001] Automatic Change Tracking (P0)
- **Library**: django-auditlog
- **Tracked Models**: ALL models with data changes
  - User, Project, Unit, Lead, Activity, Stage, Payment
- **Tracked Fields**: ALL fields on tracked models
- **Recorded Data**:
  - `actor` (User who made the change)
  - `action` (CREATE, UPDATE, DELETE)
  - `timestamp` (datetime)
  - `object_type` (model name)
  - `object_id` (record ID)
  - `changes` (JSON: field → {old_value, new_value})
  - `remote_addr` (IP address)
- **Immutable**: Audit logs cannot be edited or deleted
- **Retention**: Keep indefinitely

#### [REQ-AUD-002] Audit Log Display (P0)
- **Object-level**: Timeline of changes in detail pages
  - e.g., Lead detail shows: "أحمد changed stage from جديد to متابعة"
- **Global view**: Admin → full audit log with filters
  - Filter by: user, model, action, date range
  - Search by: object ID or user name
  - Pagination: 50 per page
- **User-level**: View all changes by specific user

#### [REQ-AUD-003] Custom Audit Events (P0)
- Stage change (with from/to)
- Lead assignment (old sales → new sales)
- Login/Logout events
- Data import events
- Document upload/delete events

---

### 3.9 Client Requests Module [requests]

#### [REQ-REQ-001] Client Request CRUD (P1)
- **Purpose**: When a client wants something not currently available
- **Fields**:
  - `lead` (FK to Lead, required)
  - `request_type` (FK to DynamicChoiceOption - شقة، فيلا، أرض...)
  - `description` (text, required)
  - `budget_min` (decimal, optional)
  - `budget_max` (decimal, optional)
  - `preferred_area_min` (decimal, optional)
  - `preferred_area_max` (decimal, optional)
  - `preferred_location` (string, optional)
  - `preferred_bedrooms` (integer, optional)
  - `status` (choices: open, matched, fulfilled, cancelled)
  - `notes` (text, optional)
  - `created_by` (FK to User, auto)
  - `created_at`, `updated_at` (datetime, auto)
- **Business Rules**:
  - When new unit is added, check against open requests
  - Notify sales if match found
  - Track request fulfillment rate

---

### 3.10 Payments Module [payments]

#### [REQ-PAY-001] Simple Payment Tracking (P1)
- **Fields**:
  - `lead` (FK to Lead, required)
  - `unit` (FK to Unit, required)
  - `amount` (decimal, required)
  - `payment_type` (FK to DynamicChoiceOption - دفعة أولى، قسط، دفعة نهائية...)
  - `payment_method` (FK to DynamicChoiceOption - نقد، تحويل، شيك...)
  - `due_date` (date, required)
  - `paid_date` (date, optional)
  - `status` (choices: pending, paid, overdue, cancelled)
  - `receipt_number` (string, optional)
  - `notes` (text, optional)
  - `created_by` (FK to User, auto)
  - `created_at` (datetime, auto)
- **Business Rules**:
  - Auto-mark as overdue if past due_date and not paid
  - Notification for upcoming payments (3 days before)
  - Total paid vs total price summary per deal
  - Cannot exceed unit price in total payments

---

### 3.11 Suggestions Module [leads/services]

#### [REQ-SUG-001] Unit Matching Algorithm (P1)
- **Input**: Lead preferences (budget, type, area, bedrooms, project)
- **Process**:
  1. Filter available units only
  2. Match budget range (unit price within lead's budget)
  3. Match unit type if specified
  4. Match bedrooms if specified
  5. Match area range if specified
  6. Prioritize preferred project
  7. Score and rank results
- **Output**: Ranked list of matching units
- **Display**: Card list in lead detail page with match score
- **Scoring**:
  - Budget match: 30 points
  - Type match: 25 points
  - Bedrooms match: 20 points
  - Area match: 15 points
  - Preferred project: 10 points bonus

---

### 3.12 Import/Export Module [data_io]

#### [REQ-IO-001] Lead Import from Excel (P1)
- **Template**: Downloadable Excel template with column headers
- **Columns**: full_name, phone, email, source, budget_min, budget_max, notes
- **Process**:
  1. Upload Excel file
  2. Validate data (required fields, formats)
  3. Show preview with validation errors
  4. User confirms import
  5. Create leads with audit log
- **Error Handling**: Row-by-row error reporting, skip invalid rows

#### [REQ-IO-002] Data Export (P1)
- Export leads list to Excel
- Export reports to Excel/PDF
- Include filters in export
- Date range selection

---

### 3.13 Settings Module [settings_app]

#### [REQ-SET-001] Dynamic Choices Management (P0)
- **Categories**:
  - Project Types (سكني، تجاري، مختلط...)
  - Unit Types (شقة، فيلا، تاون هاوس...)
  - Unit Statuses (متاح، محجوز، مباع...)
  - Lead Sources (فيسبوك، واتساب...)
  - Activity Types (اتصال، اجتماع...)
  - Document Types (عقد، هوية...)
  - Payment Types (دفعة أولى، قسط...)
  - Payment Methods (نقد، تحويل...)
  - Nationalities (مصري، سعودي...)
  - Pipeline Stages

#### [REQ-SET-002] System Settings (P1)
- **Fields**:
  - `currency_code` (string - EGP, SAR, AED...)
  - `currency_symbol` (string - ج.م، ر.س، د.إ...)
  - `company_name` (string)
  - `company_logo` (image)
  - `default_language` (ar/en)
  - `items_per_page` (integer, default 25)
  - `notification_enabled` (boolean)

---

### 3.14 Internationalization [i18n]

#### [REQ-I18N-001] Bilingual Support (P2)
- **Primary**: Arabic (RTL)
- **Secondary**: English (LTR)
- **Implementation**: Django i18n framework
- **Scope**: All UI text, labels, messages, errors
- **User Setting**: Each user can choose preferred language
- **Data**: Model fields support dual language (name + name_ar)

---

## 4. Non-Functional Requirements

### 4.1 Performance Requirements

#### [REQ-PERF-001] Response Times
| Operation | Target | Max |
|-----------|--------|-----|
| Page load (cached) | < 500ms | 1s |
| Page load (uncached) | < 1.5s | 3s |
| API response (list) | < 300ms | 1s |
| API response (detail) | < 200ms | 500ms |
| Dashboard load | < 2s | 4s |
| Search results | < 500ms | 1.5s |
| File upload (10MB) | < 5s | 10s |
| Report generation | < 3s | 8s |
| WebSocket connection | < 1s | 3s |

#### [REQ-PERF-002] Database Optimization
- **Indexing**: All foreign keys, commonly filtered fields, search fields
- **Query Optimization**: Use `select_related()` and `prefetch_related()`
- **Pagination**: All list views paginated (no unlimited queries)
- **Caching**: Cache frequently accessed data (stages, types, statuses)
- **N+1 Prevention**: Monitor and eliminate N+1 queries
- **Database Indexes**:
  ```python
  # Key indexes to create
  Lead: [assigned_to, current_stage, source, created_at, phone]
  Unit: [project, unit_type, status, price]
  Activity: [lead, scheduled_at, assigned_to, is_completed]
  Notification: [user, is_read, created_at]
  AuditLog: [actor, timestamp, content_type]
  ```

#### [REQ-PERF-003] Frontend Optimization
- **HTMX**: Partial page updates (no full page reloads)
- **Lazy Loading**: Load images and heavy components on scroll
- **Asset Minification**: CSS/JS minification in production
- **Browser Caching**: Static assets with cache headers
- **Debounced Search**: 300ms debounce on search inputs
- **Infinite Scroll**: Option for long lists

### 4.2 Security Requirements

#### [REQ-SEC-001] Authentication
- Password hashing: PBKDF2 (Django default)
- Session timeout: 8 hours
- CSRF protection on all forms
- Secure cookie flags in production

#### [REQ-SEC-002] Authorization
- Server-side permission checks on every request
- No client-side only permission logic
- API authentication: JWT with refresh tokens
- File access control: Check permissions before serving

#### [REQ-SEC-003] Data Protection
- SQL injection prevention (ORM)
- XSS prevention (template auto-escaping)
- File upload validation (type, size)
- HTTPS in production
- Sensitive data not in logs

### 4.3 Usability Requirements

#### [REQ-UX-001] Design Principles
- **Consistency**: Same patterns across all pages
- **Feedback**: Loading states, success/error messages
- **Efficiency**: Maximum 3 clicks to any feature
- **Accessibility**: Proper labels, contrast ratios
- **Responsiveness**: Works on desktop, tablet, mobile

#### [REQ-UX-002] UI Guidelines
- **Color Palette**: Modern, professional, accessible
- **Typography**: Cairo font (Arabic/English support)
- **Icons**: Bootstrap Icons (consistent set)
- **Spacing**: 8px grid system
- **Forms**: Inline validation, clear labels, placeholder text
- **Tables**: Sortable headers, row actions, bulk actions
- **Modals**: Confirmation dialogs for destructive actions
- **Toast Notifications**: Auto-dismiss after 5 seconds

---

## 5. API Specification Summary

### 5.1 API Versioning
- Base URL: `/api/v1/`
- Authentication: JWT (Bearer token)
- Content-Type: `application/json`
- Pagination: `?page=1&page_size=25`
- Error format: `{"detail": "error message", "code": "ERROR_CODE"}`

### 5.2 Endpoint Groups
| Group | Endpoints | Auth Required |
|-------|-----------|--------------|
| Auth | `/api/v1/auth/` | No (login only) |
| Users | `/api/v1/users/` | Yes (Admin) |
| Projects | `/api/v1/projects/` | Yes |
| Units | `/api/v1/units/` | Yes |
| Leads | `/api/v1/leads/` | Yes |
| Pipeline | `/api/v1/pipeline/` | Yes |
| Activities | `/api/v1/activities/` | Yes |
| Notifications | `/api/v1/notifications/` | Yes |
| Reports | `/api/v1/reports/` | Yes |
| Settings | `/api/v1/settings/` | Yes (Admin) |

### 5.3 Standard Response Format
```json
{
  "status": "success",
  "data": { ... },
  "meta": {
    "page": 1,
    "page_size": 25,
    "total_count": 156,
    "total_pages": 7
  }
}
```

---

## 6. Data Dictionary

### 6.1 Key Entities

| Entity | Table | Description | Est. Records (Year 1) |
|--------|-------|-------------|----------------------|
| User | auth_user + accounts_userprofile | System users | 10-50 |
| Role | accounts_role | User roles | 3-10 |
| Project | projects_project | Real estate projects | 10-50 |
| Unit | projects_unit | Individual units | 500-5000 |
| Lead | leads_lead | Potential clients | 1000-50000 |
| Activity | activities_activity | Sales activities | 5000-100000 |
| Stage | pipeline_stage | Sales pipeline stages | 5-15 |
| Notification | notifications_notification | User notifications | 10000-500000 |
| AuditLog | auditlog_logentry | Change records | 50000-1000000 |
| Payment | payments_payment | Payment records | 500-10000 |
| ClientRequest | requests_clientrequest | Unfulfilled requests | 100-5000 |

---

## 7. Acceptance Criteria

### 7.1 Definition of Done
- [ ] Feature implemented and working
- [ ] API endpoint tested with Postman/DRF browsable API
- [ ] Permissions enforced and tested with different roles
- [ ] Audit log recording all changes
- [ ] RTL design verified
- [ ] Responsive on mobile viewport
- [ ] Error handling with user-friendly messages
- [ ] Loading states for async operations
- [ ] Unit tests for critical business logic

### 7.2 Performance Acceptance
- [ ] Page loads under 2 seconds
- [ ] No N+1 queries
- [ ] All lists paginated
- [ ] Search returns in under 1 second
- [ ] WebSocket connects within 1 second
