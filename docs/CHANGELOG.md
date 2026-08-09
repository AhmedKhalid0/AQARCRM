# AQAR CRM - Project Changelog

All notable changes to the AQAR CRM project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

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

