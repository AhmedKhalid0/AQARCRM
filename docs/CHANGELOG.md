# AQAR CRM - Project Changelog

All notable changes to the AQAR CRM project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [2.0.0] - 2026-12-26

### Added - Flagship Open-Source Release, Portals, R2 Storage & Modular SaaS Gating
- **Pillar 4 — Buyer Self-Service & Post-Sales Portal (`apps/client_portal`)**:
  - Passwordless phone + 6-digit OTP authentication (`ClientAccount`, `ClientOTP`) with strict session isolation.
  - Real-time buyer financial ledger displaying contracted units, installment schedules, payment statuses, and cheque progress.
  - Construction progress milestones (`ConstructionMilestone`) with completion percentages and private Cloudflare R2 photo/drone galleries.
  - Digital unit handover, snagging inspection checklists, and post-sales maintenance/service ticketing workflows.
- **Multi-Tier Broker Partner Portal (`apps/brokers`)**:
  - Hierarchical external agency roles (`broker_admin` and `broker_agent`) with project-level access scoping (`allowed_projects`).
  - Independent split commission rates for broker agencies and executing sub-agents, alongside configurable `first_deal_only` vs. `all_deals` lifetime policies.
  - Live countdown temporary unit reservations (`BrokerUnitHold`) with configurable hold durations, per-agent active hold caps, automatic expiry release, and direct contract conversion.
- **Multi-Tenant Cloudflare R2 Storage Engine (`apps/common`)**:
  - Tenant-isolated private R2 object prefixes with zero egress fees and optional tenant **Bring Your Own Storage (BYOS)** support.
  - Per-tenant GB storage quota enforcement tied to SaaS subscription plans.
  - Fail-closed, role-gated presigned media proxy issuing short-lived 15-minute presigned URLs.
- **Granular SaaS Feature Gating & Master Cockpit (`apps/saas_master`, `apps/settings_app`)**:
  - Database-per-Tenant isolation (`aqar_<slug>`) with automated CLI and dashboard provisioning, suspension, and scheduled off-site backups.
  - Modular feature flags per subscription plan/tenant alongside `max_users`, storage GB, and monthly AI token limits.
- **Open-Source Community & Release Infrastructure**:
  - Released under **Apache License 2.0 (`Apache-2.0`)** with mandatory source & author attribution (`LICENSE` + `NOTICE`).
  - Added `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `.gitattributes`, and GitHub Issue/PR templates (`.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md`).
  - Published flagship bilingual documentation (`README.md` in English + `README.ar.md` in Arabic) with 7 real production UI screenshots in `docs/images/`.
  - Expanded automated test coverage to **757 passing pytest tests (100% pass rate)**, including dedicated security hardening suites.

### Security - Enterprise Security Hardening
- **AI SQL Guardrail**: Hardened `ai_assistant` analytical SQL execution with strict read-only `SELECT` allowlisting, rejecting mutations, stacked statements, and sensitive credential/auth tables.
- **HMAC-SHA256 Webhook Authentication**: Enforced cryptographic signature verification on inbound WhatsApp Cloud API, Meta Lead Ads, and VoIP webhooks.
- **Fail-Closed Media & Portal Isolation**: Blocked unauthorized cross-tenant, cross-broker, and cross-buyer data/media access across CRM views, broker portals, client portals, and presigned R2 endpoints.
- **OTP Rate Limiting & Brute-Force Lockouts**: Added cooldowns, single-use invalidation, and attempt lockouts on buyer portal OTP issuance and verification.
- **SSRF Defense & Container Hardening**: Blocked private/loopback/link-local IP targets on outbound HTTP integrations, migrated production Docker services to non-root execution, hardened Nginx security headers, and restricted OpenAPI docs (`/api/docs/`, `/api/redoc/`, `/api/schema/`) to admin/staff users.

### Changed - Workspace Hygiene & Deployment Alignment
- Removed tracked backup archives (`backups/`) and local agent tooling (`.agents/`) from version control and updated `.gitignore` (while allowing tracked documentation screenshots in `docs/images/`).
- Sanitized deployment guides (`docs/DEPLOYMENT.md`) and documentation diagrams to use RFC-safe placeholder domains (`*.example.com`).
- Standardized Docker production quick-start instructions around `.env.production.example` and hardened `docker-compose.yml`.

---

## [1.2.0] - 2026-08-20

### Added - User Profile Self-Management & Secure Password Change (`ACC-01` & `ACC-02`)
- **Self Profile Page (`/profile/`)**:
  - Built comprehensive, luxury tabbed profile view (`templates/accounts/profile.html`) styled with AQAR CRM design system.
  - Personal Information tab allowing users to edit first name, last name, official email (with uniqueness validation), direct phone number, and upload avatar photos with instant preview.
  - Role & Permissions tab displaying dynamic cards of all authorized modules and privileges based on the user's role.
  - Activity & Performance KPIs tab showing assigned leads count, completed tasks, closed contracts/deals, and total sales volume generated.
- **Secure Self Password Change View & API**:
  - Implemented `UserPasswordChangeCustomForm` requiring old password verification, strict password length and complexity validation, and confirmation matching.
  - Preserved active user sessions without forced logout via `update_session_auth_hash`.
  - Added interactive password visibility toggle (`bi-eye` / `bi-eye-slash`).
  - Added `/api/v1/auth/change-password/` and enhanced `/api/v1/auth/me/` (GET/PUT/PATCH) REST API endpoints for mobile applications.
- **UI & Layout Integration**:
  - Connected topbar user menu dropdown to the new `/profile/` route.
  - Added full avatar image rendering support across the top navbar, user dropdown, and sidebar footer with smart letter-initial fallback.
  - Linked the sidebar user card directly to the profile view.
- **Automated Test Suite**:
  - Added `tests/test_profile_and_password.py` with 12 comprehensive unit and integration tests (100% pass rate).

## [1.1.0] - 2026-08-20

### Added - Official Legal Sales Contract Generator Engine (`PAY-01`)
- **Arabic Number-to-Words Engine (`Tafqeet`)**:
  - Developed custom Arabic monetary converter (`apps/payments/services/tafqeet.py`) supporting amounts up to trillions, decimals, piastres, currencies (EGP, SAR, AED, USD), and grammar prefixes/suffixes.
- **Contract Templates & Paper Layout Engine**:
  - Added `ContractTemplate`, `ContractClause`, and `GeneratedContract` models with full A4 visual customization (Cairo / Amiri / Tajawal / Changa fonts, 6 frame styles, primary/secondary branding colors, dynamic watermark, and margin controls).
  - Seeded standard default Egyptian sales contract template with 8 legally-verified clauses.
  - Built `ContractEngine` with 30+ smart placeholder tags (`{company_name}`, `{lead_name}`, `{unit_price_words}`, `{installments_table}`, etc.) and automated HTML installments table rendering.
- **Dashboard & Interactive Designer**:
  - Full template visual designer with tabbed interface, interactive smart tag chip inserter, template duplication, default template switcher, and live realistic A4 paper preview.
  - Invoice-specific contract generator view (`/contracts/<id>/contract/`) with template switcher, live iframe A4 preview, instant A4 printing, PDF download, direct WhatsApp client sharing, custom clause override modal, and approved version snapshot archiving.
- **REST APIs & Security**:
  - Added `ContractTemplateViewSet` and `GeneratedContractViewSet` under `/api/v1/contracts/templates/` and `/api/v1/contracts/generated/`.
  - Added tokenized secure public legal view (`/contracts/public/legal/<token>/`) for client contract previews.
- **Company Legal Information & Settings**:
  - Enhanced `SystemSettings` and `SystemSettingsForm` with commercial registration number (`company_commercial_register`), tax card (`company_tax_card`), legal representative (`company_representative`), and official title (`company_representative_title`).
  - Added dedicated legal section in General Settings dashboard (`templates/settings_app/settings_dashboard.html`).
- **Contract Parties & National ID Form (`InvoiceLegalPartiesForm`)**:
  - Added legal party override fields to `Invoice`: `buyer_legal_name`, `buyer_national_id`, `buyer_nationality`, `buyer_address`, `buyer_phone`, `seller_legal_name`, `seller_representative`, `seller_representative_title`.
  - Added an interactive modal form in the Contract Generator view (`/contracts/<id>/contract/`) allowing instant modification of official contract names and national IDs with automatic preview refresh.
  - Added collapsible legal parties section in new contract creation wizard (`templates/payments/invoice_create.html`).
  - Updated `ContractEngine.get_placeholders_dict()` to prioritize official legal party overrides over informal CRM defaults with automatic fallback.
- **Automated Test Suite**:
  - Added `tests/test_legal_contracts.py` with 15 comprehensive test cases covering Tafqeet, ContractEngine, legal parties save, template CRUD, generation, snapshotting, and APIs (434/434 project tests passing, 100%).

## [1.0.0] - 2026-08-20

### Added - Complete Mobile REST APIs & Interactive OpenAPI/Swagger Documentation (`API-01` & `API-02`)
- **Full REST API Surface**:
  - `apps/payments`: ViewSets for Invoices (`statement` action), Installments (`pay` action), Payments, Penalties, Attachments, and PaymentPlanTemplates.
  - `apps/cheques`: ViewSets for Cheques (`collect` and `bounce` actions), Portfolios, and Action Logs.
  - `apps/client_requests`: ViewSets for ClientRequests (`matching_units` action) and RequestStatuses.
  - `apps/commissions`: ViewSets for CommissionPlans, DealCommissions (`approve` and `pay` actions), and SalesTargets.
  - `apps/brokers`: ViewSets for BrokerCompanies and BrokerCommissions.
  - `apps/notifications`: ViewSets for Notifications (`mark_read`, `mark_all_read`, `unread_count` actions).
  - `apps/reports`: APIViews for Executive KPIs (`/api/v1/reports/kpis/`) and 12-Month Cash Flow Forecast (`/api/v1/reports/cash-flow-summary/`).
  - `apps/sms`: ViewSets for SMSTemplates, SMSCampaigns, SMSMessageLogs, and instant SMS API (`/api/v1/sms/send/`).
  - `apps/whatsapp`: Instant message API (`/api/v1/whatsapp/send/`).
  - `apps/ai_assistant`: AI Chat analytical endpoint (`/api/v1/ai/chat/`) and AI Lead Summary (`/api/v1/ai/leads/{id}/summary/`).
- **OpenAPI 3.0 & Swagger UI**:
  - Integrated `drf-spectacular` OpenAPI 3.0 schema generation at `/api/schema/`.
  - Interactive Swagger UI documentation at `/api/docs/`.
  - Redoc documentation interface at `/api/redoc/`.
- **JWT Authentication & Permissions**:
  - Protected endpoints with JWT Bearer tokens and role-based permissions (`/api/v1/auth/login/`, `/api/v1/auth/refresh/`, `/api/v1/auth/me/`).
- **Automated Test Suite**:
  - Added `tests/test_complete_rest_apis.py` covering all new endpoints, serializers, permissions, and documentation routes (418/418 tests passing across the entire project, 100%).

---

## [0.9.0] - 2026-08-20

### Added - Background Tasks & Scheduler Governance (`SYS-01`)
- **Celery & Redis Architecture**: Distributed task queue integration with auto-discovery across all 19 applications.
- **Django Celery Beat & Results**: Database-backed periodic task scheduler (`DatabaseScheduler`) with `django-celery-results` storage.
- **Automation & Background Governance Center**:
  - Added dedicated interactive tab in `/settings/` (**المهام الخلفية والأتمتة**).
  - Independent toggle switches and frequency/duration controls for every task (stale leads, visit reminders, installment reminders, overdue installments, cheques, request matching, notifications cleanup).
  - Instant "تشغيل تجريبي الآن" (Run Now) AJAX trigger for testing any task live with real-time JSON result dialog.
- **Background & Scheduled Tasks**:
  - `check_stale_leads_task` (leads app)
  - `send_activity_reminders_task` & `mark_overdue_activities_task` (activities app)
  - `check_overdue_installments_task` & `send_upcoming_installment_reminders_task` (payments app)
  - `check_maturing_cheques_task` (cheques app)
  - `match_client_requests_with_units_task` (client_requests app)
  - `cleanup_old_notifications_task` & `broadcast_notification_task` (notifications app)
  - `send_whatsapp_message_async` & `broadcast_whatsapp_campaign_task` (whatsapp app)
  - `send_sms_message_async` & `broadcast_sms_campaign_task` (sms app)
  - `evaluate_monthly_sales_targets_task` (commissions app)
- **Automated Test Suite**: Added `tests/test_celery_tasks.py` and `tests/test_automation_settings.py` (all passing, 403/403 tests passing).

---

## [0.8.0] - 2026-08-20

### Added - Cash Flow & Collections Forecast Report (`REP-01`)
- Built cash flow forecasting report with multi-year horizon filters (1m, 3m, 6m, 1y, 2y, 3y, 4y, 5y, 6y, custom date range).
- Real-time Chart.js visual projections and formatted numbers with `humanize` thousand separators.
- Export to Excel with custom styles.

---

## [0.1.0] - 2026-08-09

### Added - Project Foundation
- ✅ Created PRD (Product Requirements Document)
- ✅ Created SRS (Software Requirements Specification)
- ✅ Created Architecture Document
- ✅ Created Database Design Document
- ✅ Created API Specification
- ✅ Created UI/UX Design Guidelines
- ✅ Created Skill File for AI reference

### Decisions Made
- **Frontend Stack**: Django Templates + HTMX + Alpine.js + Bootstrap 5 RTL
- **Backend Stack**: Django 5.1 + DRF + Django Channels
- **Database**: SQLite (dev) + PostgreSQL (prod)
- **Language**: Arabic primary, English secondary
- **Authentication**: Password-based (no OTP)
- **Notifications**: Real-time via WebSocket (Django Channels)
- **Currency**: Dynamic from dashboard settings
- **Multi-tenant**: No (single company)
- **Audit Trail**: django-auditlog (track all changes)

### Requirements Confirmed
- File upload system for contracts and documents
- Simple payment tracking
- Import leads from Excel
- Export reports to Excel/PDF
- Projects from own company AND external developers
- Client request system for unavailable units
- Complete change log for all sales activities

---

## [0.3.0] - 2026-08-10

### Added - Phase 2: Leads, Pipeline & Activities
- Lead CRUD (create, list, detail, edit) with search and filters
- Kanban board (Drag & Drop via SortableJS) for pipeline management
- Quick-add lead from Kanban columns
- Stage change with history tracking from lead detail page
- Activity CRUD (create, list, edit, complete)
- Activity quick-add from lead detail page
- FullCalendar 6 integration (month/week/list views, RTL Arabic)
- Calendar events JSON API endpoint
- Status tabs (upcoming, overdue, completed) for activity list
- Updated sidebar with working navigation links
- Dashboard shows real lead counts per stage and today's activities

---

## [0.2.0] - 2026-08-09

### Added - Phase 1: Project Foundation & Core
- Django project structure with 11 apps
- Role-based authentication (Admin, Sales Manager, Sales Agent)
- Project CRUD with unit management
- User management (CRUD with role assignment)
- Audit log viewer with action filtering
- Settings dashboard (SystemSettings singleton)
- Dynamic choice system (DynamicChoice + DynamicChoiceOption)
- Base template with dark sidebar, navbar, RTL layout
- CSS design system (variables, main, components)
- Seed data management command
- REST API with JWT auth for projects

---

## [0.9.0] - 2026-08-20

### Added - Reports & Financial Forecasting (REP-01)
- 📊 **تقرير التدفقات النقدية والتنبؤ بالتحصيل (Cash Flow & Collection Forecast)**:
  - توقع وتحليل السيولة والتحصيلات القادمة بناءً على جداول استحقاق الأقساط والشيكات مع نوافذ توقع مرنة (30 يوم، 90 يوم، 6 أشهر، 12 شهر، وفترة مخصصة).
  - مؤشرات أداء رئيسية (KPIs): التدفق المتوقع، شيكات تحت التحصيل، متأخرات مستحقة، وكفاءة التحصيل (Realization Rate).
  - رسوم بيانية تفاعلية (Chart.js) لمسار التدفق التاريخي والمستقبلي وتوزيع التدفقات حسب المشاريع.
  - جدول توقع شهري تفصيلي يوضح الأقساط النقدية والشيكات البنكية المستحقة لكل شهر.
  - تصدير كامل إلى ملفات Excel عبر `export_cash_flow_report`.
  - اختبارات آلية شاملة في `apps/reports/tests/test_cash_flow.py`.

---

## [Unreleased]


### Planned - Phase 3
- [ ] Client requests system
- [ ] Lead documents upload
- [ ] Simple payment tracking
- [ ] Reports dashboard

### Planned - Phase 4
- [ ] Notifications (WebSocket via Django Channels)
- [ ] Import/Export (Excel)
- [ ] i18n (Arabic/English toggle)
- [ ] REST APIs completion
- [ ] Performance optimization & final UI polish

