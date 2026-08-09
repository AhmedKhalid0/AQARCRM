# AQAR CRM - API Specification

**Version**: 1.0  
**Date**: 2026-08-09  
**Base URL**: `/api/v1/`  
**Authentication**: JWT (Bearer Token)  
**Content-Type**: `application/json`  

---

## 1. Authentication

### 1.1 Login
```
POST /api/v1/auth/login/
```
**Request:**
```json
{
  "username": "ahmed",
  "password": "securepass123"
}
```
**Response (200):**
```json
{
  "status": "success",
  "data": {
    "access": "eyJ0eXAiOiJKV1QiLCJhbGc...",
    "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc...",
    "user": {
      "id": 1,
      "username": "ahmed",
      "full_name": "أحمد محمد",
      "email": "ahmed@company.com",
      "role": "sales_agent",
      "role_ar": "بائع"
    }
  }
}
```

### 1.2 Refresh Token
```
POST /api/v1/auth/refresh/
```
**Request:**
```json
{
  "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc..."
}
```

### 1.3 Current User
```
GET /api/v1/auth/me/
```
**Headers:** `Authorization: Bearer <access_token>`

### 1.4 Logout
```
POST /api/v1/auth/logout/
```

---

## 2. Projects

### 2.1 List Projects
```
GET /api/v1/projects/
```
**Query Parameters:**
| Param | Type | Description |
|-------|------|-------------|
| page | int | Page number (default: 1) |
| page_size | int | Items per page (default: 25) |
| search | string | Search by name, location |
| is_own_project | bool | Filter own/external projects |
| project_type | int | Filter by type ID |
| is_active | bool | Filter active/archived |
| ordering | string | Sort field (name, -created_at) |

**Response (200):**
```json
{
  "status": "success",
  "data": [
    {
      "id": 1,
      "name": "مشروع النور",
      "location": "القاهرة الجديدة",
      "project_type": {"id": 1, "name": "Residential", "name_ar": "سكني"},
      "developer": "شركة الإعمار",
      "is_own_project": false,
      "total_units": 150,
      "available_units": 85,
      "sold_units": 45,
      "reserved_units": 20,
      "logo": "/media/projects/logos/noor.jpg",
      "is_active": true,
      "created_at": "2026-01-15T10:30:00Z"
    }
  ],
  "meta": {
    "page": 1,
    "page_size": 25,
    "total_count": 12,
    "total_pages": 1
  }
}
```

### 2.2 Create Project
```
POST /api/v1/projects/
```
**Permissions:** Admin, Manager  
**Request (multipart/form-data):**
```json
{
  "name": "مشروع الياسمين",
  "location": "6 أكتوبر",
  "description": "مشروع سكني متكامل",
  "project_type_id": 1,
  "developer": "شركة الإعمار",
  "is_own_project": false
}
```

### 2.3 Get Project Detail
```
GET /api/v1/projects/{id}/
```

### 2.4 Update Project
```
PUT /api/v1/projects/{id}/
PATCH /api/v1/projects/{id}/
```

### 2.5 Project Units
```
GET /api/v1/projects/{id}/units/
```

### 2.6 Project Stats
```
GET /api/v1/projects/{id}/stats/
```
**Response:**
```json
{
  "total_units": 150,
  "units_by_status": [
    {"status": "متاح", "count": 85, "color": "#198754"},
    {"status": "محجوز", "count": 20, "color": "#ffc107"},
    {"status": "مباع", "count": 45, "color": "#dc3545"}
  ],
  "total_revenue": 45000000,
  "occupancy_rate": 43.3
}
```

---

## 3. Units

### 3.1 List Units
```
GET /api/v1/units/
```
**Query Parameters:**
| Param | Type | Description |
|-------|------|-------------|
| project | int | Filter by project ID |
| unit_type | int | Filter by type ID |
| status | int | Filter by status ID |
| price_min | decimal | Min price |
| price_max | decimal | Max price |
| area_min | decimal | Min area |
| area_max | decimal | Max area |
| bedrooms | int | Filter by bedrooms |
| search | string | Search by unit_number |
| ordering | string | Sort field |

### 3.2 Create Unit
```
POST /api/v1/units/
```
**Permissions:** Admin, Manager

### 3.3 Get/Update/Delete Unit
```
GET    /api/v1/units/{id}/
PUT    /api/v1/units/{id}/
PATCH  /api/v1/units/{id}/
DELETE /api/v1/units/{id}/
```

---

## 4. Leads

### 4.1 List Leads
```
GET /api/v1/leads/
```
**Note:** Sales agents see only their leads. Managers/Admin see all.

**Query Parameters:**
| Param | Type | Description |
|-------|------|-------------|
| search | string | Search name, phone, email |
| stage | int | Filter by stage ID |
| source | int | Filter by source ID |
| assigned_to | int | Filter by sales agent |
| budget_min | decimal | Min budget |
| budget_max | decimal | Max budget |
| created_after | date | Created after date |
| created_before | date | Created before date |
| is_active | bool | Active/archived |
| ordering | string | Sort field |

### 4.2 Create Lead
```
POST /api/v1/leads/
```
**Request:**
```json
{
  "full_name": "محمد سعيد",
  "phone": "+201234567890",
  "phone_alt": "",
  "email": "mohammed@email.com",
  "source_id": 1,
  "assigned_to_id": 3,
  "budget_min": 500000,
  "budget_max": 800000,
  "preferred_project_id": 1,
  "preferred_unit_type_id": 1,
  "preferred_bedrooms": 3,
  "preferred_area_min": 120,
  "preferred_area_max": 180,
  "preferred_location": "القاهرة الجديدة",
  "notes": "مهتم بالشراء للسكن"
}
```

### 4.3 Get Lead Detail
```
GET /api/v1/leads/{id}/
```
**Response includes:** Lead data + current stage + assigned sales + recent activities + documents count

### 4.4 Change Lead Stage
```
POST /api/v1/leads/{id}/change-stage/
```
**Request:**
```json
{
  "stage_id": 3,
  "notes": "تم ترتيب زيارة للموقع"
}
```
**Business Logic:**
1. Validate stage transition
2. Update lead.current_stage
3. Create LeadStageHistory entry
4. Create audit log
5. Send notification if manager watching

### 4.5 Lead Suggestions
```
GET /api/v1/leads/{id}/suggestions/
```
**Response:**
```json
{
  "data": [
    {
      "unit": {
        "id": 45,
        "unit_number": "A-305",
        "project_name": "مشروع النور",
        "unit_type": "شقة",
        "price": 650000,
        "area": 150,
        "bedrooms": 3,
        "status": "متاح"
      },
      "match_score": 85,
      "match_details": {
        "budget": true,
        "type": true,
        "bedrooms": true,
        "area": true,
        "project": false
      }
    }
  ]
}
```

### 4.6 Lead Stage History
```
GET /api/v1/leads/{id}/history/
```

### 4.7 Lead Activities
```
GET /api/v1/leads/{id}/activities/
```

### 4.8 Lead Documents
```
GET    /api/v1/leads/{id}/documents/
POST   /api/v1/leads/{id}/documents/     (multipart/form-data)
DELETE /api/v1/leads/{id}/documents/{doc_id}/
```

### 4.9 Reassign Lead
```
POST /api/v1/leads/{id}/reassign/
```
**Permissions:** Admin, Manager  
**Request:**
```json
{
  "assigned_to_id": 5,
  "notes": "نقل العميل لسارة"
}
```

---

## 5. Pipeline

### 5.1 List Stages
```
GET /api/v1/pipeline/stages/
```

### 5.2 Kanban Board Data
```
GET /api/v1/pipeline/board/
```
**Query Parameters:**
| Param | Type | Description |
|-------|------|-------------|
| assigned_to | int | Filter by sales agent |
| source | int | Filter by source |

**Response:**
```json
{
  "data": {
    "stages": [
      {
        "id": 1,
        "name_ar": "جديد",
        "color": "#6c757d",
        "leads_count": 15,
        "leads": [
          {
            "id": 101,
            "full_name": "محمد سعيد",
            "phone": "+201234567890",
            "assigned_to_name": "أحمد",
            "days_in_stage": 3,
            "budget_max": 800000,
            "source_name": "فيسبوك"
          }
        ]
      }
    ]
  }
}
```

### 5.3 Move Lead (Drag & Drop)
```
POST /api/v1/pipeline/move/
```
**Request:**
```json
{
  "lead_id": 101,
  "to_stage_id": 2,
  "notes": "تم التواصل عبر الهاتف"
}
```

---

## 6. Activities

### 6.1 List Activities
```
GET /api/v1/activities/
```
**Query Parameters:**
| Param | Type | Description |
|-------|------|-------------|
| lead | int | Filter by lead |
| type | int | Filter by activity type |
| is_completed | bool | Filter completed/pending |
| date_from | date | From date |
| date_to | date | To date |
| assigned_to | int | Filter by user |

### 6.2 Create Activity
```
POST /api/v1/activities/
```

### 6.3 Complete Activity
```
POST /api/v1/activities/{id}/complete/
```
**Request:**
```json
{
  "outcome": "العميل مهتم وسيزور الموقع غداً"
}
```

### 6.4 Calendar Data
```
GET /api/v1/activities/calendar/
```
**Query Parameters:**
| Param | Type | Description |
|-------|------|-------------|
| start | date | Calendar start date |
| end | date | Calendar end date |

**Response (FullCalendar format):**
```json
[
  {
    "id": 1,
    "title": "اجتماع - محمد سعيد",
    "start": "2026-08-10T10:00:00",
    "end": "2026-08-10T11:00:00",
    "color": "#6f42c1",
    "extendedProps": {
      "lead_id": 101,
      "lead_name": "محمد سعيد",
      "activity_type": "اجتماع",
      "is_completed": false
    }
  }
]
```

---

## 7. Notifications

### 7.1 List Notifications
```
GET /api/v1/notifications/
```

### 7.2 Unread Count
```
GET /api/v1/notifications/unread-count/
```
**Response:**
```json
{"unread_count": 5}
```

### 7.3 Mark as Read
```
POST /api/v1/notifications/{id}/read/
```

### 7.4 Mark All as Read
```
POST /api/v1/notifications/read-all/
```

### 7.5 WebSocket Endpoint
```
ws://host/ws/notifications/
```
**Message format (received):**
```json
{
  "type": "notification",
  "title": "عميل جديد",
  "message": "تم تعيين العميل محمد سعيد لك",
  "url": "/leads/101/",
  "unread_count": 6
}
```

---

## 8. Reports

### 8.1 Sales Performance
```
GET /api/v1/reports/sales-performance/
```
**Query Parameters:** `date_from`, `date_to`, `agent_id`

### 8.2 Project Statistics
```
GET /api/v1/reports/project-stats/
```
**Query Parameters:** `project_id`

### 8.3 Pipeline Statistics
```
GET /api/v1/reports/pipeline-stats/
```

---

## 9. Client Requests

### 9.1 CRUD
```
GET    /api/v1/client-requests/
POST   /api/v1/client-requests/
GET    /api/v1/client-requests/{id}/
PUT    /api/v1/client-requests/{id}/
PATCH  /api/v1/client-requests/{id}/
```

### 9.2 Match Request
```
GET /api/v1/client-requests/{id}/matches/
```

---

## 10. Payments

### 10.1 CRUD
```
GET    /api/v1/payments/
POST   /api/v1/payments/
GET    /api/v1/payments/{id}/
PUT    /api/v1/payments/{id}/
```

### 10.2 Lead Payment Summary
```
GET /api/v1/leads/{id}/payments/summary/
```
**Response:**
```json
{
  "unit_price": 650000,
  "total_paid": 200000,
  "remaining": 450000,
  "payments": [
    {"id": 1, "amount": 100000, "type": "دفعة أولى", "status": "paid", "paid_date": "2026-01-15"},
    {"id": 2, "amount": 100000, "type": "قسط", "status": "paid", "paid_date": "2026-02-15"},
    {"id": 3, "amount": 100000, "type": "قسط", "status": "pending", "due_date": "2026-03-15"}
  ]
}
```

---

## 11. Settings

### 11.1 Dynamic Choices
```
GET    /api/v1/settings/dynamic-choices/              # All categories
GET    /api/v1/settings/dynamic-choices/{category}/    # Options for category
POST   /api/v1/settings/dynamic-choices/               # Create category
POST   /api/v1/settings/dynamic-choices/{id}/options/  # Add option
PUT    /api/v1/settings/dynamic-choices/options/{id}/  # Update option
```

### 11.2 Convenience Endpoints
```
GET /api/v1/settings/unit-types/
GET /api/v1/settings/unit-statuses/
GET /api/v1/settings/lead-sources/
GET /api/v1/settings/activity-types/
GET /api/v1/settings/stages/
GET /api/v1/settings/system/
PUT /api/v1/settings/system/    (Admin only)
```

---

## 12. Audit Log

### 12.1 List Audit Entries
```
GET /api/v1/audit/
```
**Permissions:** Admin (all), Manager (own team)  
**Query Parameters:**
| Param | Type | Description |
|-------|------|-------------|
| actor | int | Filter by user ID |
| content_type | string | Filter by model (lead, unit, etc.) |
| action | int | 0=CREATE, 1=UPDATE, 2=DELETE |
| date_from | date | From date |
| date_to | date | To date |
| object_id | string | Filter by object ID |

### 12.2 Object History
```
GET /api/v1/audit/object/{content_type}/{object_id}/
```
**Example:** `GET /api/v1/audit/object/lead/101/`

---

## 13. Import/Export

### 13.1 Import Leads
```
POST /api/v1/import/leads/
```
**Request:** `multipart/form-data` with Excel file  
**Response:**
```json
{
  "status": "success",
  "data": {
    "total_rows": 50,
    "imported": 47,
    "errors": [
      {"row": 12, "field": "phone", "error": "Invalid phone format"},
      {"row": 23, "field": "email", "error": "Invalid email"},
      {"row": 45, "field": "full_name", "error": "Required field missing"}
    ]
  }
}
```

### 13.2 Download Import Template
```
GET /api/v1/import/leads/template/
```

### 13.3 Export
```
GET /api/v1/export/leads/?format=xlsx&date_from=2026-01-01
GET /api/v1/export/reports/sales-performance/?format=xlsx
```

---

## 14. Error Response Format

```json
{
  "status": "error",
  "code": "VALIDATION_ERROR",
  "message": "بيانات غير صالحة",
  "errors": {
    "phone": ["رقم الهاتف غير صالح"],
    "budget_max": ["يجب أن يكون أكبر من الحد الأدنى"]
  }
}
```

### Standard Error Codes
| Code | HTTP Status | Description |
|------|-------------|-------------|
| VALIDATION_ERROR | 400 | Invalid input data |
| AUTHENTICATION_REQUIRED | 401 | Not logged in |
| PERMISSION_DENIED | 403 | Insufficient permissions |
| NOT_FOUND | 404 | Resource not found |
| CONFLICT | 409 | Duplicate or conflict |
| RATE_LIMITED | 429 | Too many requests |
| SERVER_ERROR | 500 | Internal error |
