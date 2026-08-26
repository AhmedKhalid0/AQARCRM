# AQAR CRM

نظام إدارة علاقات العملاء للعقارات | Real Estate CRM System

## Tech Stack
- **Backend**: Django 5.1 + Django REST Framework
- **Frontend**: Django Templates + HTMX + Alpine.js + Bootstrap 5 RTL
- **Real-time**: Django Channels (WebSocket)
- **Database**: SQLite (dev) / PostgreSQL (prod)
- **Audit**: django-auditlog

## Features
- 🏗️ Project & Unit Management
- 👥 Lead Management & Sales Pipeline
- 📊 Kanban Board (Drag & Drop)
- 📅 Calendar & Activities
- 🔔 Real-time Notifications
- 📈 Reports & Analytics
- 💡 Smart Unit Suggestions
- 📋 Client Requests
- 💳 Simple Payment Tracking
- 📜 Complete Audit Trail
- 🌐 Bilingual (Arabic/English)
- 📱 REST APIs (Mobile-ready)

## Documentation
See `/docs/` for full documentation:
- PRD, SRS, Architecture, Database Design, API Spec, UI/UX Guidelines
- [Feature Roadmap & Tracker](docs/ROADMAP.md) - خريطة الطريق وتتبع تنفيذ الخصائص

## Setup
```bash
# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements/development.txt

# Run migrations
python manage.py migrate

# Seed initial data
python manage.py seed_data

# Run server
python manage.py runserver
```

## License
Private - All rights reserved.
