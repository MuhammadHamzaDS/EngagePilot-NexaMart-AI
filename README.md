# EngagePilot AI - Intelligent E-Commerce Automation Platform

EngagePilot AI is a connector-based AI business automation platform
integrated with NexaMart, a modern fashion e-commerce store.

## Core Modules

- EngagePilot AI Agent Service
- AI Owner Dashboard
- AI Customer Support Widget
- NexaMart E-Commerce Backend
- NexaMart React Storefront
- WhatsApp AI Shopping Agent
- AI Personal Color Studio Pro
- AI Virtual Try-On Integration

## Key Features

- Natural language shopping assistance
- Product discovery and inventory checking
- Cart and order management
- Cash on Delivery checkout
- Customer authentication
- WhatsApp shopping integration
- Personalized color recommendations
- Facial landmark and appearance analysis
- Intelligent outfit color combinations
- Catalog-based product recommendations
- Connector-based architecture

## Technology Stack

| Component | Technology |
|---|---|
| AI Agent | FastAPI, LangGraph, Groq |
| Store Backend | Django REST Framework |
| Frontend | React, Vite |
| Database | PostgreSQL, pgvector |
| ORM | Django ORM, SQLAlchemy |
| WhatsApp | Meta WhatsApp Cloud API |
| Computer Vision | MediaPipe, OpenCV |
| Virtual Try-On | FASHN API integration |

## Project Structure

    EngagePilot-NexaMart/
    ├── EngagePilot-AI/
    │   ├── agent-service/
    │   ├── owner-dashboard/
    │   ├── customer-widget/
    │   └── documentation/
    ├── ecommerce-web/
    │   ├── backend/
    │   └── frontend/
    ├── whatsapp-agent/
    └── README.md

## Local Development Ports

| Service | Port |
|---|---|
| EngagePilot AI | 8000 |
| Django Backend | 8001 |
| Temporary Django Development Port | 8011 |
| WhatsApp Webhook | 8002 |
| WhatsApp Monitor | 8003 |
| React Storefront | 5173 |

## AI Color Studio

The Color Studio uses local computer vision processing to provide:

- 360 generated color entries
- 12 seasonal palette profiles
- 10 personalized palette categories
- Facial contrast and visible iris color estimation
- Outfit color combinations
- Catalog-based clothing recommendations

Seasonal recommendations are heuristic styling suggestions.

## AI Model Setup

Download the MediaPipe Face Landmarker model:

https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task

Place it inside:

    ecommerce-web/backend/apps/color_advisor/ai_models/

## Security and Privacy

Environment variables, API credentials, private databases,
customer uploads and local backups are excluded from version control.

Configure the required environment variables locally before running
the application.

## Development Status

Active development.

Pending work includes PDF color reports, live virtual try-on
verification, WhatsApp voice messages, complete integration testing
and production deployment.

## Project Type

Final Year Project - AI-Powered E-Commerce Automation Platform
