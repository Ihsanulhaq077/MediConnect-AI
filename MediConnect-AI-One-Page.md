# 🏥 MediConnect AI

## AI-Powered Doctor Recommendation & Automated Hospital Appointment Booking System

### Project Overview
A comprehensive Final Year Project (FYP) for BS Software Engineering that addresses critical healthcare access challenges by enabling patients to describe symptoms in natural language, receive AI-assisted specialty recommendations, and book appointments seamlessly — all while maintaining medical safety and data privacy standards.

### Core Features
- **AI Symptom Analysis**: NLP/LLM processing of patient symptom descriptions with specialty suggestion
- **Transparent Doctor Ranking**: Multi-criteria ranking with explanations (specialty, qualifications, availability, location, fee, feedback)
- **Secure Appointment Booking**: Transactional database operations with concurrency controls to prevent double-booking
- **Hospital Search & Location**: City/area/specialty filtering with verified hospital information
- **Role-Based Access**: Patient, Doctor, Hospital Staff, and Super Administrator roles
- **RAG Knowledge Base**: Authoritative medical information with source citations
- **Notification System**: Email confirmations and appointment reminders
- **Hospital Dashboard**: Staff management of doctor profiles, schedules, and appointments

### Technical Stack
- **Frontend**: Next.js, React, TypeScript, Tailwind CSS
- **Backend**: Python, FastAPI, SQLAlchemy, Pydantic
- **Database**: PostgreSQL with pgvector for semantic retrieval
- **AI/Frameworks**: LangChain, LangGraph for controlled multi-step workflows
- **Background Processing**: Redis for caching and job infrastructure
- **Testing**: Pytest for backend, frontend testing tools

### Key Design Principles
1. **Safety First**: System never claims diagnosis; always recommends professional evaluation
2. **LLM Interprets, Backend Validates**: Structured outputs with Pydantic; all tool calls validated
3. **Data Isolation**: Hospital data strictly isolated; staff access only their own records
4. **Transparent Ranking**: Explainable algorithm; missing data not treated as negative rating
5. **Mock Mode**: Fully functional without paid AI services for development/testing

### Research Foundation
- Reviewed peer-reviewed healthcare AI papers and existing appointment systems
- Investigated realistic doctor/hospital data sources in Pakistani healthcare context
- Examined LangGraph workflow patterns for medical assistant applications
- Documented research gap: limited integrated systems combining NLP specialty suggestion with transparent doctor ranking and secure booking

### Academic & Safety Commitments
- No fabricated doctors, qualifications, reviews, or fees
- Emergency warnings for urgent symptoms with immediate care guidance
- Clear distinction between educational content and medical advice
- Patient consent and privacy controls throughout
- Audit logging for all sensitive operations

### Project Status
**Phase 0 Complete**: Repository inspection and proposal planning documents created
- docs/01_FYP_PROPOSAL.md
- docs/02_REQUIREMENTS_SRS.md
- docs/03_SYSTEM_ARCHITECTURE.md
- docs/04_DATABASE_DESIGN.md

Next: Phase 1 — Project Foundation (authentication, database setup, development configuration)