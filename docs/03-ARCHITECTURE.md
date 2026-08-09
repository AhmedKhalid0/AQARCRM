# AQAR CRM - System Architecture Document

**Version**: 1.0  
**Date**: 2026-08-09  
**Related**: [PRD](./01-PRD.md) | [SRS](./02-SRS.md) | [Database Design](./04-DATABASE-DESIGN.md)

---

## 1. Architecture Overview

### 1.1 High-Level Architecture

```mermaid
graph TB
    subgraph Client["Client Layer"]
        Browser["Web Browser<br/>HTMX + Alpine.js + Bootstrap 5"]
        MobileApp["Mobile App<br/>(Future - REST API)"]
    end
    
    subgraph Web["Web Server Layer"]
        Nginx["Nginx<br/>Reverse Proxy + Static Files"]
    end
    
    subgraph App["Application Layer"]
        Django["Django 5.1<br/>WSGI (Gunicorn)"]
        Daphne["Daphne<br/>ASGI (WebSocket)"]
        DRF["Django REST Framework<br/>API Layer"]
    end
    
    subgraph Services["Business Logic Layer"]
        Auth["Auth Service"]
        LeadSvc["Lead Service"]
        PipelineSvc["Pipeline Service"]
        SuggestionSvc["Suggestion Service"]
        NotifSvc["Notification Service"]
        AuditSvc["Audit Service"]
        ReportSvc["Report Service"]
        ImportSvc["Import/Export Service"]
    end
    
    subgraph Data["Data Layer"]
        PG["PostgreSQL 16"]
        Redis["Redis<br/>Channel Layer + Cache"]
        Media["Media Storage<br/>File System"]
    end
    
    Browser --> Nginx
    MobileApp --> Nginx
    Nginx --> Django
    Nginx --> Daphne
    Django --> DRF
    Django --> Services
    DRF --> Services
    Daphne --> NotifSvc
    Services --> PG
    Services --> Redis
    Services --> Media
```

### 1.2 Django Project Structure

```
d:\AQARCRM\
│
├── manage.py                     # Django management
├── requirements/
│   ├── base.txt                  # Shared dependencies
│   ├── development.txt           # Dev-only (debug toolbar, etc.)
│   └── production.txt            # Prod-only (gunicorn, etc.)
│
├── config/                       # Project configuration
│   ├── __init__.py
│   ├── asgi.py                   # ASGI (WebSocket)
│   ├── wsgi.py                   # WSGI (HTTP)
│   ├── urls.py                   # Root URL configuration
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py               # Common settings
│   │   ├── development.py        # Dev overrides
│   │   └── production.py         # Prod overrides
│   └── routing.py                # WebSocket routing
│
├── apps/                         # Application modules
│   ├── __init__.py
│   │
│   ├── accounts/                 # User & Auth module
│   │   ├── __init__.py
│   │   ├── models.py             # Role, UserProfile
│   │   ├── serializers.py        # DRF serializers
│   │   ├── views.py              # Template views
│   │   ├── api_views.py          # API viewsets
│   │   ├── urls.py               # Web URL patterns
│   │   ├── api_urls.py           # API URL patterns
│   │   ├── permissions.py        # Custom permission classes
│   │   ├── forms.py              # Django forms
│   │   ├── signals.py            # User signals
│   │   ├── middleware.py         # Language, audit middleware
│   │   ├── admin.py
│   │   ├── apps.py
│   │   └── tests/
│   │       ├── test_models.py
│   │       ├── test_views.py
│   │       └── test_api.py
│   │
│   ├── projects/                 # Projects & Units module
│   │   ├── __init__.py
│   │   ├── models.py             # Project, Unit, UnitType, UnitStatus, ProjectImage
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── api_views.py
│   │   ├── urls.py
│   │   ├── api_urls.py
│   │   ├── filters.py            # Django-filter filtersets
│   │   ├── forms.py
│   │   ├── admin.py
│   │   ├── apps.py
│   │   └── tests/
│   │
│   ├── leads/                    # Lead management module
│   │   ├── __init__.py
│   │   ├── models.py             # Lead, LeadSource, LeadInterest, LeadDocument
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── api_views.py
│   │   ├── urls.py
│   │   ├── api_urls.py
│   │   ├── services.py           # Suggestion engine, matching logic
│   │   ├── filters.py
│   │   ├── forms.py
│   │   ├── signals.py            # Auto-notifications, audit
│   │   ├── admin.py
│   │   ├── apps.py
│   │   └── tests/
│   │
│   ├── pipeline/                 # Sales pipeline module
│   │   ├── __init__.py
│   │   ├── models.py             # Stage, LeadStageHistory
│   │   ├── serializers.py
│   │   ├── views.py              # Kanban board view
│   │   ├── api_views.py
│   │   ├── urls.py
│   │   ├── api_urls.py
│   │   ├── services.py           # Stage transition logic
│   │   ├── forms.py
│   │   ├── admin.py
│   │   ├── apps.py
│   │   └── tests/
│   │
│   ├── activities/               # Activities & Calendar module
│   │   ├── __init__.py
│   │   ├── models.py             # Activity, ActivityType
│   │   ├── serializers.py
│   │   ├── views.py              # Calendar view
│   │   ├── api_views.py
│   │   ├── urls.py
│   │   ├── api_urls.py
│   │   ├── forms.py
│   │   ├── admin.py
│   │   ├── apps.py
│   │   └── tests/
│   │
│   ├── notifications/            # Notifications module
│   │   ├── __init__.py
│   │   ├── models.py             # Notification
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── api_views.py
│   │   ├── urls.py
│   │   ├── api_urls.py
│   │   ├── consumers.py          # WebSocket consumers
│   │   ├── signals.py            # Auto-create notifications
│   │   ├── services.py           # Send notification logic
│   │   ├── admin.py
│   │   ├── apps.py
│   │   └── tests/
│   │
│   ├── reports/                  # Reports module
│   │   ├── __init__.py
│   │   ├── views.py
│   │   ├── api_views.py
│   │   ├── urls.py
│   │   ├── api_urls.py
│   │   ├── services.py           # Report generation, aggregation
│   │   ├── exporters.py          # Excel/PDF export
│   │   ├── apps.py
│   │   └── tests/
│   │
│   ├── client_requests/          # Client requests module
│   │   ├── __init__.py
│   │   ├── models.py             # ClientRequest
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── api_views.py
│   │   ├── urls.py
│   │   ├── api_urls.py
│   │   ├── services.py           # Request matching logic
│   │   ├── forms.py
│   │   ├── admin.py
│   │   ├── apps.py
│   │   └── tests/
│   │
│   ├── payments/                 # Payments module
│   │   ├── __init__.py
│   │   ├── models.py             # Payment
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── api_views.py
│   │   ├── urls.py
│   │   ├── api_urls.py
│   │   ├── forms.py
│   │   ├── admin.py
│   │   ├── apps.py
│   │   └── tests/
│   │
│   ├── settings_app/             # Dynamic settings module
│   │   ├── __init__.py
│   │   ├── models.py             # DynamicChoice, SystemSettings
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── api_views.py
│   │   ├── urls.py
│   │   ├── api_urls.py
│   │   ├── forms.py
│   │   ├── context_processors.py # Global template context
│   │   ├── admin.py
│   │   ├── apps.py
│   │   └── tests/
│   │
│   └── audit/                    # Audit trail module
│       ├── __init__.py
│       ├── models.py             # Custom audit entries (if needed)
│       ├── views.py              # Audit log views
│       ├── api_views.py
│       ├── urls.py
│       ├── api_urls.py
│       ├── middleware.py         # Request audit middleware
│       ├── apps.py
│       └── tests/
│
├── templates/                    # Global templates
│   ├── base.html                 # Master template
│   ├── partials/                 # HTMX partial templates
│   │   ├── _messages.html
│   │   ├── _pagination.html
│   │   └── _loading.html
│   ├── components/               # Reusable UI components
│   │   ├── _sidebar.html
│   │   ├── _navbar.html
│   │   ├── _notification_bell.html
│   │   ├── _modal_form.html
│   │   ├── _confirm_dialog.html
│   │   ├── _data_table.html
│   │   ├── _stat_card.html
│   │   ├── _empty_state.html
│   │   └── _breadcrumb.html
│   ├── accounts/
│   │   ├── login.html
│   │   ├── profile.html
│   │   ├── user_list.html
│   │   └── user_form.html
│   ├── projects/
│   │   ├── project_list.html
│   │   ├── project_detail.html
│   │   ├── project_form.html
│   │   ├── unit_list.html
│   │   ├── unit_detail.html
│   │   └── unit_form.html
│   ├── leads/
│   │   ├── lead_list.html
│   │   ├── lead_detail.html
│   │   ├── lead_form.html
│   │   └── partials/
│   │       ├── _lead_card.html
│   │       ├── _lead_suggestions.html
│   │       ├── _lead_timeline.html
│   │       └── _lead_documents.html
│   ├── pipeline/
│   │   ├── kanban_board.html
│   │   └── partials/
│   │       ├── _kanban_column.html
│   │       └── _kanban_card.html
│   ├── activities/
│   │   ├── activity_list.html
│   │   ├── activity_form.html
│   │   └── calendar.html
│   ├── reports/
│   │   ├── sales_performance.html
│   │   ├── project_stats.html
│   │   └── pipeline_stats.html
│   ├── notifications/
│   │   └── notification_list.html
│   ├── client_requests/
│   │   ├── request_list.html
│   │   └── request_form.html
│   ├── payments/
│   │   ├── payment_list.html
│   │   └── payment_form.html
│   ├── settings_app/
│   │   ├── settings_dashboard.html
│   │   └── partials/
│   │       └── _dynamic_choice_form.html
│   └── audit/
│       ├── audit_log.html
│       └── partials/
│           └── _audit_entry.html
│
├── static/                       # Static assets
│   ├── css/
│   │   ├── main.css              # Custom styles
│   │   ├── variables.css         # CSS custom properties
│   │   ├── components.css        # Component styles
│   │   ├── dashboard.css         # Dashboard-specific
│   │   ├── kanban.css            # Kanban board
│   │   └── rtl-fixes.css         # RTL adjustments
│   ├── js/
│   │   ├── app.js                # Core JS (minimal)
│   │   ├── kanban.js             # Kanban drag & drop
│   │   ├── notifications.js      # WebSocket connection
│   │   ├── charts.js             # Chart.js configurations
│   │   └── calendar-init.js      # FullCalendar initialization
│   ├── vendor/                   # Third-party (CDN fallback)
│   │   ├── htmx.min.js
│   │   ├── alpine.min.js
│   │   └── sortablejs.min.js
│   └── images/
│       ├── logo.svg
│       ├── favicon.ico
│       └── empty-states/
│
├── media/                        # User uploads (gitignored)
│   ├── projects/
│   │   └── logos/
│   ├── profiles/
│   └── documents/
│
├── locale/                       # Translations
│   ├── ar/
│   │   └── LC_MESSAGES/
│   │       ├── django.po
│   │       └── django.mo
│   └── en/
│       └── LC_MESSAGES/
│
├── docs/                         # Documentation
│   ├── 01-PRD.md
│   ├── 02-SRS.md
│   ├── 03-ARCHITECTURE.md
│   ├── 04-DATABASE-DESIGN.md
│   ├── 05-API-SPECIFICATION.md
│   ├── 06-UI-UX-GUIDELINES.md
│   └── CHANGELOG.md
│
├── .env.example                  # Environment variables template
├── .gitignore
├── Dockerfile                    # (Future) Docker support
└── docker-compose.yml            # (Future) Docker Compose
```

---

## 2. Module Dependency Diagram

```mermaid
graph TB
    config["config<br/>(Settings)"] --> accounts
    config --> all["All Apps"]
    
    accounts["accounts<br/>(Users & Roles)"] --> leads
    accounts --> projects
    accounts --> activities
    accounts --> notifications
    accounts --> audit
    
    settings_app["settings_app<br/>(Dynamic Choices)"] --> projects
    settings_app --> leads
    settings_app --> activities
    settings_app --> payments
    settings_app --> client_requests
    
    projects["projects<br/>(Projects & Units)"] --> leads
    projects --> payments
    projects --> client_requests
    
    leads["leads<br/>(Lead Management)"] --> pipeline
    leads --> activities
    leads --> notifications
    leads --> payments
    leads --> client_requests
    
    pipeline["pipeline<br/>(Sales Stages)"] --> leads
    pipeline --> notifications
    
    activities["activities<br/>(Calendar & Actions)"] --> notifications
    
    notifications["notifications<br/>(WebSocket Alerts)"]
    
    reports["reports<br/>(Analytics)"] --> leads
    reports --> projects
    reports --> pipeline
    reports --> activities
    reports --> payments
    
    audit["audit<br/>(Change Log)"] --> accounts
    
    style config fill:#6c757d,color:#fff
    style accounts fill:#dc3545,color:#fff
    style projects fill:#28a745,color:#fff
    style leads fill:#0d6efd,color:#fff
    style pipeline fill:#fd7e14,color:#fff
    style activities fill:#6f42c1,color:#fff
    style notifications fill:#20c997,color:#fff
    style reports fill:#e83e8c,color:#fff
    style settings_app fill:#17a2b8,color:#fff
    style audit fill:#ffc107,color:#000
    style client_requests fill:#795548,color:#fff
    style payments fill:#607d8b,color:#fff
```

---

## 3. Request Flow

### 3.1 Web Request Flow (HTMX)

```mermaid
sequenceDiagram
    participant B as Browser
    participant H as HTMX
    participant N as Nginx
    participant D as Django View
    participant S as Service Layer
    participant DB as Database
    participant WS as WebSocket
    
    B->>H: User clicks action
    H->>N: HTTP Request (with HX-Request header)
    N->>D: Route to view
    D->>D: Check permissions
    D->>S: Call service
    S->>DB: Query/Update
    DB-->>S: Result
    S->>S: Create audit log
    S-->>D: Return data
    D->>D: Render partial template
    D-->>N: HTML fragment
    N-->>H: Response
    H->>B: Swap DOM element
    
    Note over S,WS: If notification needed
    S->>WS: Send notification
    WS->>B: Push to user
```

### 3.2 API Request Flow (for Mobile)

```mermaid
sequenceDiagram
    participant M as Mobile App
    participant N as Nginx
    participant A as DRF APIView
    participant S as Service Layer
    participant DB as Database
    
    M->>N: HTTP Request (Bearer JWT)
    N->>A: Route to API view
    A->>A: Validate JWT token
    A->>A: Check permissions
    A->>A: Validate input (Serializer)
    A->>S: Call service
    S->>DB: Query/Update
    DB-->>S: Result
    S-->>A: Return data
    A->>A: Serialize response
    A-->>N: JSON response
    N-->>M: Response
```

---

## 4. Performance Architecture

### 4.1 Caching Strategy

```python
# Cache layers and TTL

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': 'redis://localhost:6379/1',
    }
}

# What to cache:
# 1. Dynamic choices/options - TTL: 1 hour (invalidate on change)
# 2. User roles & permissions - TTL: 30 minutes
# 3. Stage list - TTL: 1 hour (invalidate on change)
# 4. Dashboard stats - TTL: 5 minutes
# 5. Unit type/status lists - TTL: 1 hour
```

### 4.2 Query Optimization Rules

```python
# ALWAYS use select_related for FK fields
Lead.objects.select_related(
    'assigned_to', 'current_stage', 'source',
    'preferred_project', 'preferred_unit_type'
)

# ALWAYS use prefetch_related for reverse FK / M2M
Lead.objects.prefetch_related(
    'activities', 'interests', 'stage_history',
    'documents'
)

# NEVER do this (N+1):
for lead in leads:
    print(lead.assigned_to.first_name)  # Extra query per lead!

# ALWAYS paginate:
from django.core.paginator import Paginator
paginator = Paginator(queryset, 25)
```

### 4.3 Database Indexes

```python
# Critical indexes for performance
class Lead(models.Model):
    class Meta:
        indexes = [
            models.Index(fields=['assigned_to', 'current_stage']),
            models.Index(fields=['created_at']),
            models.Index(fields=['phone']),
            models.Index(fields=['is_active', 'assigned_to']),
        ]

class Activity(models.Model):
    class Meta:
        indexes = [
            models.Index(fields=['lead', 'scheduled_at']),
            models.Index(fields=['assigned_to', 'is_completed']),
            models.Index(fields=['scheduled_at']),
        ]

class Unit(models.Model):
    class Meta:
        indexes = [
            models.Index(fields=['project', 'status']),
            models.Index(fields=['price']),
            models.Index(fields=['unit_type', 'status']),
        ]
```

---

## 5. WebSocket Architecture (Notifications)

```mermaid
graph LR
    subgraph Browser
        JS["notifications.js"]
    end
    
    subgraph Server
        Consumer["NotificationConsumer"]
        Signal["Django Signal"]
        Service["NotificationService"]
    end
    
    subgraph Infrastructure
        Redis["Redis<br/>Channel Layer"]
    end
    
    JS -->|"ws://host/ws/notifications/"| Consumer
    Consumer -->|Subscribe| Redis
    Signal -->|"Trigger"| Service
    Service -->|"Create Notification"| DB[(Database)]
    Service -->|"group_send"| Redis
    Redis -->|"Push"| Consumer
    Consumer -->|"JSON message"| JS
    
    style Redis fill:#dc3545,color:#fff
    style Consumer fill:#0d6efd,color:#fff
```

### 5.1 WebSocket Consumer

```python
# notifications/consumers.py
class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope["user"]
        self.group_name = f"notifications_{self.user.id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def send_notification(self, event):
        await self.send(text_data=json.dumps({
            'type': 'notification',
            'title': event['title'],
            'message': event['message'],
            'url': event.get('url', ''),
            'unread_count': event.get('unread_count', 0),
        }))
```

---

## 6. Security Architecture

### 6.1 Authentication Flow

```mermaid
graph TD
    A[User] -->|Login| B{Valid Credentials?}
    B -->|Yes| C{Account Active?}
    B -->|No| D[Increment Failure Count]
    D --> E{Failures >= 5?}
    E -->|Yes| F[Lock 15 minutes]
    E -->|No| G[Show Error]
    C -->|Yes| H[Create Session + CSRF Token]
    C -->|No| I[Show Inactive Error]
    H --> J[Redirect to Dashboard]
    
    K[API Client] -->|Login| L{Valid Credentials?}
    L -->|Yes| M[Return JWT Token]
    L -->|No| N[401 Unauthorized]
    M --> O[Include token in Authorization header]
```

### 6.2 Permission Middleware Flow

```python
# Every request goes through:
# 1. SessionMiddleware (session auth)
# 2. AuthenticationMiddleware (attach user)
# 3. CustomPermissionMiddleware (role check)

# View level:
@login_required
@permission_required('admin', 'manager')
def manage_users(request):
    ...

# Object level:
class LeadViewSet(ModelViewSet):
    def get_queryset(self):
        user = self.request.user
        if user.profile.role.name == 'sales_agent':
            return Lead.objects.filter(assigned_to=user)
        return Lead.objects.all()
```

---

## 7. Deployment Architecture (Production)

```
┌──────────────────────────────────┐
│          Nginx                    │
│  (Reverse Proxy + Static Files)  │
│  Port 80/443                     │
├──────────────┬───────────────────┤
│              │                   │
│   ┌──────────▼────────┐  ┌──────▼──────────┐
│   │  Gunicorn          │  │  Daphne          │
│   │  (WSGI - HTTP)     │  │  (ASGI - WS)     │
│   │  4 workers         │  │  1 worker         │
│   │  Port 8000         │  │  Port 8001        │
│   └──────────┬─────────┘  └──────┬───────────┘
│              │                   │
│   ┌──────────▼───────────────────▼───────────┐
│   │            Django Application             │
│   └──────────┬──────────────┬────────────────┘
│              │              │
│   ┌──────────▼──────┐  ┌───▼────────────────┐
│   │  PostgreSQL 16   │  │  Redis 7            │
│   │  Port 5432       │  │  Port 6379          │
│   │  (Database)      │  │  (Cache + Channels) │
│   └─────────────────┘  └────────────────────┘
└──────────────────────────────────┘
```
