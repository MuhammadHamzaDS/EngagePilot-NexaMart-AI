 cd "C:\Users\Leovo\OneDrive\Desktop\agent\EngagePilot-NexaMart-Ready"

@'
<div align="center">

<img src="ecommerce-web/frontend/public/fashion/banners/hero.png" width="100%" alt="NexaMart Fashion">

# ✦ EngagePilot AI × NexaMart ✦

### INTELLIGENT COMMERCE · PERSONALIZED FASHION · AUTONOMOUS AI

<p>
<img src="https://img.shields.io/badge/PROJECT-Final%20Year%20Project-D4AF37?style=for-the-badge">
<img src="https://img.shields.io/badge/STATUS-Active%20Development-228B22?style=for-the-badge">
<img src="https://img.shields.io/badge/AI-Intelligent%20Automation-6C63FF?style=for-the-badge">
</p>

**A next-generation AI-powered fashion commerce platform combining conversational agents, computer vision, personalized recommendations and WhatsApp shopping automation.**

<p>
<a href="#overview">Overview</a> •
<a href="#core-modules">Features</a> •
<a href="#system-architecture">Architecture</a> •
<a href="#technology-stack">Technology</a> •
<a href="#getting-started">Installation</a> •
<a href="#development-roadmap">Roadmap</a>
</p>

</div>

---

## ◈ Overview

**EngagePilot AI** is a connector-based intelligent business automation platform integrated with **NexaMart**, a modern fashion e-commerce ecosystem.

The platform combines natural-language interaction, real commerce capabilities, computer vision and personalized shopping assistance into a connected customer experience.

Unlike conventional chatbots, EngagePilot is designed to execute authorized business operations using verified backend data rather than generating fictional transactions.

---

## ◈ Technology Stack

<div align="center">

<img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white">
<img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white">
<img src="https://img.shields.io/badge/Django-092E20?style=for-the-badge&logo=django&logoColor=white">
<img src="https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB">
<img src="https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white">
<img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white">
<img src="https://img.shields.io/badge/Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white">
<img src="https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white">
<img src="https://img.shields.io/badge/MediaPipe-0097A7?style=for-the-badge">
<img src="https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge">
<img src="https://img.shields.io/badge/Groq-F55036?style=for-the-badge">
<img src="https://img.shields.io/badge/WhatsApp-25D366?style=for-the-badge&logo=whatsapp&logoColor=white">
<img src="https://img.shields.io/badge/SQLAlchemy-D71F00?style=for-the-badge">
<img src="https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white">

</div>

---

## ◈ Core Modules

<table>
<tr>
<td width="50%" valign="top">

### 🤖 EngagePilot AI Engine

- Natural-language understanding
- LangGraph agent orchestration
- Groq LLM integration
- Retrieval-Augmented Generation
- Connector-based architecture
- Business capability execution
- Customer identity verification
- Transaction confirmation
- Conversation management

</td>
<td width="50%" valign="top">

### 🛍️ NexaMart Fashion Platform

- Premium fashion storefront
- Product catalog management
- Size and color variants
- Inventory management
- Shopping cart and wishlist
- Checkout and order management
- Reviews and ratings
- Shipping and tracking
- Coupons and promotions

</td>
</tr>

<tr>
<td width="50%" valign="top">

### 💬 WhatsApp AI Agent

- Conversational shopping
- English and Roman Urdu
- Secure email OTP registration
- WhatsApp account linking
- Product recommendations
- Cash on Delivery checkout
- Order tracking and cancellation
- Customer complaints
- Ticket management
- Order lifecycle notifications

</td>
<td width="50%" valign="top">

### 🎨 AI Personal Color Studio

- Computer vision analysis
- MediaPipe facial landmarks
- Facial skin color estimation
- CIELAB color processing
- Facial contrast analysis
- Visible iris color estimation
- Seasonal palette classification
- Personalized clothing palettes
- Outfit color combinations
- Catalog product matching

</td>
</tr>

<tr>
<td width="50%" valign="top">

### 👔 AI Virtual Try-On

- Product-page integration
- Customer photo upload
- Garment selection
- Virtual visualization workflow
- External AI provider integration
- Live generation pending validation

</td>
<td width="50%" valign="top">

### 📊 Business Administration

- Owner dashboard
- Store administration
- Product and category management
- Inventory monitoring
- Order management
- Customer support
- Integration management
- Business audit records
- Capability execution monitoring

</td>
</tr>
</table>

---

## ◈ Fashion Collections

<table>
<tr>
<td width="33%" align="center">
<img src="ecommerce-web/frontend/public/fashion/collections/men.png" width="100%" alt="Men's collection">
<h3>MEN</h3>
Eastern & Western Wear
</td>
<td width="33%" align="center">
<img src="ecommerce-web/frontend/public/fashion/collections/women.png" width="100%" alt="Women's collection">
<h3>WOMEN</h3>
Elegance & Luxury
</td>
<td width="33%" align="center">
<img src="ecommerce-web/frontend/public/fashion/collections/kids.png" width="100%" alt="Kids' collection">
<h3>KIDS</h3>
Comfort & Style
</td>
</tr>
</table>

---

## ◈ System Architecture

```mermaid
flowchart TD

    Customer["Customer"]
    Owner["Business Owner"]

    Customer --> Website["NexaMart Storefront"]
    Customer --> WhatsApp["WhatsApp Cloud API"]

    Owner --> Dashboard["Owner Dashboard"]

    Website --> Widget["AI Customer Widget"]
    Widget --> Agent["EngagePilot AI Engine"]

    Dashboard --> Agent

    WhatsApp --> WAAgent["WhatsApp Agent"]

    Agent --> Router["LangGraph Intent Router"]

    Router --> LLM["Groq LLM"]
    Router --> RAG["Knowledge Retrieval"]
    Router --> Capabilities["Capability Execution"]

    Capabilities --> Connector["Commerce Connector"]

    Connector --> Backend["Django REST API"]
    WAAgent --> Backend
    Website --> Backend

    Backend --> Products["Products and Variants"]
    Backend --> Inventory["Inventory"]
    Backend --> Orders["Orders and Checkout"]
    Backend --> Support["Customer Support"]

    Backend --> ColorAI["AI Color Advisor"]
    Backend --> TryOn["Virtual Try-On Adapter"]

    ColorAI --> Vision["MediaPipe and OpenCV"]

    Agent --> AgentDB[("Agent PostgreSQL")]
    Backend --> StoreDB[("Commerce PostgreSQL")]
    Backend --> Redis[("Redis")]
    WAAgent --> SQLite[("SQLite")]

    classDef interface fill:#172A46,stroke:#D4AF37,color:#ffffff;
    classDef intelligent fill:#513B81,stroke:#A599E9,color:#ffffff;
    classDef database fill:#285943,stroke:#58A67C,color:#ffffff;

    class Website,WhatsApp,Dashboard,Widget interface;
    class Agent,Router,LLM,RAG,ColorAI,Vision,TryOn intelligent;
    class AgentDB,StoreDB,Redis,SQLite database;
```

---

## ◈ Intelligent Agent Workflow

```mermaid
flowchart LR

    A["Customer Message"] --> B["Intent Detection"]
    B --> C["Context Understanding"]
    C --> D["Capability Selection"]
    D --> E["Identity and Argument Validation"]
    E --> F{"Confirmation Required?"}
    F -- Yes --> G["Customer Confirmation"]
    F -- No --> H["Execute Capability"]
    G -- Confirmed --> H
    G -- Cancelled --> J["No Transaction"]
    H --> I["Real Backend Result"]
    I --> K["Natural Language Response"]
```

The agent is designed to retrieve live store information and perform authorized operations against the connected commerce backend. Exact natural-language variant resolution is still being refined.

---

## ◈ AI Personal Color Studio Pro

The personalized fashion advisor analyzes an uploaded image and generates clothing color suggestions using computer vision and color science.

```mermaid
flowchart TD

    A["Customer Photo Upload"]
    A --> B["Consent and Image Validation"]
    B --> C["Face Detection"]
    C --> D["478 Facial Landmarks"]
    D --> E["Facial Region Sampling"]
    E --> F["CIELAB Processing"]
    F --> G["Appearance Analysis"]
    G --> H["Seasonal Palette Ranking"]
    H --> I["Personalized Colors"]
    I --> J["Outfit Combinations"]
    I --> K["Matching NexaMart Products"]
```

| Analysis Component | Technology |
|---|---|
| Face Detection | MediaPipe |
| Facial Landmarks | Face Landmarker |
| Image Processing | OpenCV |
| Color Space | CIELAB |
| Numerical Processing | NumPy |
| Image Validation | Pillow |
| Palette Recommendation | Heuristic Styling Engine |
| Product Matching | Django Catalog |

> Photo-based color recommendations are styling suggestions. Lighting, cosmetics and camera settings can influence the analysis.

---

## ◈ Repository Structure

```text
EngagePilot-NexaMart-AI/
│
├── EngagePilot-AI/
│   ├── agent-service/
│   │   ├── app/
│   │   │   ├── agent_core/
│   │   │   ├── api/
│   │   │   ├── capabilities/
│   │   │   ├── connectors/
│   │   │   ├── llm/
│   │   │   ├── rag/
│   │   │   ├── services/
│   │   │   └── models/
│   │   └── tests/
│   ├── owner-dashboard/
│   ├── customer-widget/
│   └── documentation/
│
├── ecommerce-web/
│   ├── backend/
│   │   ├── apps/
│   │   │   ├── accounts/
│   │   │   ├── products/
│   │   │   ├── variants/
│   │   │   ├── inventory/
│   │   │   ├── carts/
│   │   │   ├── orders/
│   │   │   ├── payments/
│   │   │   ├── tickets/
│   │   │   ├── color_advisor/
│   │   │   ├── virtual_tryon/
│   │   │   ├── whatsapp_flows/
│   │   │   └── engagepilot_integration/
│   │   └── config/
│   └── frontend/
│       ├── src/
│       └── public/
│
├── whatsapp-agent/
│   ├── app/
│   ├── scripts/
│   ├── tests/
│   └── reference_store/
│
├── SETUP_WINDOWS.ps1
├── RUN_WINDOWS.cmd
├── CHECK_CONNECTION_WINDOWS.ps1
├── FINAL_SETUP_GUIDE.md
└── README.md
```

---

## ◈ Explore the Platform

| Module | Source |
|---|---|
| 🤖 EngagePilot AI Service | [Explore](EngagePilot-AI/agent-service/) |
| 📊 Owner Dashboard | [Explore](EngagePilot-AI/owner-dashboard/) |
| 💬 AI Customer Widget | [Explore](EngagePilot-AI/customer-widget/) |
| ⚙️ Django Commerce Backend | [Explore](ecommerce-web/backend/) |
| 🛍️ React Fashion Store | [Explore](ecommerce-web/frontend/) |
| 📱 WhatsApp AI Agent | [Explore](whatsapp-agent/) |
| 🎨 AI Color Advisor | [Explore](ecommerce-web/backend/apps/color_advisor/) |
| 👔 Virtual Try-On | [Explore](ecommerce-web/backend/apps/virtual_tryon/) |

---

## ◈ Getting Started

### Clone Repository

```bash
git clone https://github.com/MuhammadHamzaDS/EngagePilot-NexaMart-AI.git
cd EngagePilot-NexaMart-AI
```

Repository access is required.

### Prerequisites

- Python
- Node.js and npm
- PostgreSQL
- pgvector
- Redis
- Git
- Required external provider credentials

### Configuration

Follow the detailed [Windows Setup Guide](FINAL_SETUP_GUIDE.md).

Create local environment files from the relevant `.env.example` files and configure your own database connections and provider credentials.

### Django Backend

After configuring the database and Python virtual environment:

```powershell
cd ecommerce-web/backend

.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\.venv\Scripts\python.exe manage.py check

.\.venv\Scripts\python.exe manage.py migrate --check

.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001
```

### React Frontend

```powershell
cd ecommerce-web/frontend

npm ci

npm run dev
```

### Development Services

| Service | Default Port |
|---|---|
| EngagePilot AI Agent | 8000 |
| Django Backend | 8001 |
| WhatsApp Webhook | 8002 |
| WhatsApp Monitor | 8003 |
| React Storefront | 5173 |

---

## ◈ Security Architecture

```mermaid
flowchart LR

    A["Client Request"] --> B["Authentication"]
    B --> C["Identity Verification"]
    C --> D["Authorization"]
    D --> E["Input Validation"]
    E --> F["Confirmation if Required"]
    F --> G["Business Operation"]
    G --> H["Audit and Response"]
```

- JWT-based customer authentication
- Email OTP verification
- Secure WhatsApp account linking
- Signed webhook validation
- Capability access policies
- Customer ownership verification
- Explicit checkout confirmation
- Environment-based credential management
- Photo analysis consent
- Password hashing
- Rate limiting and audit records

Credentials, private databases and customer uploads must not be committed to source control.

---

## ◈ Development Verification

| Development Check | Status |
|---|---|
| WhatsApp registration regression tests | ✅ Passed |
| Concurrent registration protection | ✅ Passed |
| Encrypted WhatsApp Flow registration | ✅ Passed |
| Django system checks | ✅ Passed |
| React production build | ✅ Passed |
| Clothing variant stock verification | ✅ Passed |
| Order cancellation and stock restoration | ✅ Passed |
| Facial landmark analysis on sample photo | ✅ Passed |
| Initial GitHub synchronization | ✅ Complete |

These results represent recorded development checkpoints rather than full production certification.

---

## ◈ Development Roadmap

- [x] Core e-commerce platform
- [x] EngagePilot AI architecture
- [x] Connector-based capability execution
- [x] Owner dashboard
- [x] Customer AI widget
- [x] WhatsApp shopping agent
- [x] Secure OTP registration
- [x] Fashion storefront redesign
- [x] Clothing variants and inventory
- [x] Advanced AI Color Advisor
- [x] Seasonal color palette engine
- [x] Outfit and product recommendations
- [x] Virtual Try-On interface
- [x] GitHub repository setup
- [ ] Complete natural-language clothing variant resolution
- [ ] Live Virtual Try-On generation
- [ ] Professional downloadable AI Color PDF
- [ ] WhatsApp voice-note understanding
- [ ] Pashto language support
- [ ] Complete end-to-end regression testing
- [ ] Production deployment

---

<div align="center">

# ✦ ENGAGEPILOT AI ✦

### Where Artificial Intelligence Meets Fashion

<img src="https://img.shields.io/badge/Artificial%20Intelligence-6C63FF?style=for-the-badge">
<img src="https://img.shields.io/badge/Computer%20Vision-009688?style=for-the-badge">
<img src="https://img.shields.io/badge/Intelligent%20Commerce-D4AF37?style=for-the-badge">

### Final Year Project

**Designed to transform traditional online shopping into a personalized, intelligent and conversational experience.**

<a href="https://github.com/MuhammadHamzaDS/EngagePilot-NexaMart-AI">
<img src="https://img.shields.io/badge/GitHub-MuhammadHamzaDS-181717?style=for-the-badge&logo=github">
</a>

**Built with Python, React & Artificial Intelligence**

</div>
'@ | Set-Content README.md -Encoding utf8

Write-Host "SUCCESS: Premium README created" -ForegroundColor Green

git add README.md

gitleaks git --staged --redact

if ($LASTEXITCODE -eq 0) {
    git commit -m "Add premium GitHub README with visual architecture and project documentation"
    if ($LASTEXITCODE -eq 0) {
        git push
    }
}
