# UTH Chatbot

**English** | [Tiếng Việt](README.vi.md)

**An AI assistant for UTH students — conversations, personal information, and class schedules in one place.**

UTH Chatbot is a web application for students at the University of Transport Ho Chi Minh City (UTH). It combines Vietnamese-language conversations through Google Gemini with personal data retrieved from UTH Portal. Students can verify their Portal account, view class schedules, and manage conversation history through one interface.

The project is designed for local client–server use, with **React, Python/FastAPI, and MySQL** as its selected architecture. Gemini and Portal features require Internet access.

> **Development status:** The existing application includes authentication, conversation management, basic AI responses, and Portal integration. The unified Python application API is a development milestone; the diagram below describes that target. Component startup commands are not yet a complete end-to-end setup guide.

## Contents

- [Features](#features)
- [Architecture and technology](#architecture-and-technology)
- [Project structure](#project-structure)
- [Local development](#local-development)
- [Configuration](#configuration)
- [Usage](#usage)
- [Current limitations](#current-limitations)
- [Roadmap](#roadmap)

## Features

| Area | Current application capabilities |
| --- | --- |
| Chatbot account | Sign in with a student ID and password. Create a local account automatically when the ID is not registered. Protect application APIs with JWT. |
| Portal verification | Verify Portal credentials separately and update the name, student ID, faculty/program, and verification status when available. |
| AI conversations | Ask questions in Vietnamese. Gemini receives the current question and basic student context to personalize its response. |
| Class schedules | Retrieve day/week schedule data from Portal and display the date, subject, room, and time in a table. See the date-handling limitation below. |
| Conversation history | Create, reopen, rename, pin, unpin, and delete conversations. Use the first user message as the initial title. |
| Storage and access | Store accounts, conversations, and messages in MySQL. Check conversation ownership against the signed-in account. |

## Architecture and technology

The selected backend architecture groups application APIs, AI logic, and Portal integration into one FastAPI service, organized into modules by responsibility.

~~~mermaid
flowchart TD
    Student[Student] --> Frontend[React web interface]
    Frontend --> Backend[Python / FastAPI]
    Backend --> Auth[Authentication and authorization]
    Backend --> Chat[Conversations and messages]
    Backend --> AI[AI service]
    Backend --> PortalService[Portal integration]
    Auth --> DB[(MySQL)]
    Chat --> DB
    AI --> Gemini[Google Gemini API]
    PortalService --> Portal[UTH Portal]
~~~

| Layer | Technology | Role |
| --- | --- | --- |
| Frontend | React, Vite, React Router | Web interface, development tooling, and routing |
| Styling | Tailwind CSS, Lucide React | Layout, styling, and icons |
| Backend architecture | Python, FastAPI, Uvicorn | Unified application API and Portal integration |
| Validation and Portal access | Pydantic, curl_cffi | Request validation and Portal HTTP requests |
| Database | MySQL | The students, conversations, and messages tables |
| AI | Google Gemini API | Natural-language responses |
| Authentication | JWT | Authenticated access to application APIs |

Node.js and npm are required for the React/Vite frontend toolchain.

## Project structure

~~~text
UTH_ChatBot/
├── src/
│   ├── assets/            # Images and branding
│   ├── components/       # Shared UI and schedule table
│   ├── pages/            # Login and chat screens
│   ├── App.jsx           # Routes and route guard
│   └── main.jsx          # Frontend entry point
├── public/               # Public assets
├── Python_UTH/
│   ├── api_service.py    # FastAPI Portal profile and schedule endpoints
│   ├── Start.bat         # Windows Portal-service launcher
│   └── proxies.txt       # Optional local proxy configuration
├── server/               # Existing application API and database modules
├── package.json          # Frontend dependencies and scripts
├── vite.config.js        # Vite configuration
├── README.md             # English documentation
└── README.vi.md          # Vietnamese documentation
~~~

This tree describes the current local layout. Backend packaging will be documented alongside the unified FastAPI implementation.

## Local development

### Prerequisites

- Node.js and npm compatible with package.json.
- Python with venv and pip available.
- Local MySQL for application data.
- A Gemini API key for AI responses.
- A valid UTH Portal account for personal profile and schedule retrieval.

The following commands apply to the complete local project checkout containing the files listed above.

### Frontend

From the project directory containing package.json:

~~~powershell
npm ci
npm run dev
~~~

Open the URL printed by Vite.

| Command | Purpose |
| --- | --- |
| npm run build | Build the frontend |
| npm run preview | Preview the frontend build |
| npm run lint | Run ESLint |

### Python Portal service

In a separate PowerShell terminal, from the project root:

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install fastapi uvicorn pydantic curl_cffi
Set-Location Python_UTH
..\.venv\Scripts\python.exe -m uvicorn api_service:app --host 127.0.0.1 --port 8000
~~~

Interactive API documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | /api/auth-and-info | Authenticate with Portal and retrieve available profile data |
| POST | /api/get-schedule?date=YYYY-MM-DD&scope=day | Retrieve a day's class schedule |
| POST | /api/get-schedule?date=YYYY-MM-DD&scope=week | Retrieve a week's class schedule |

Both endpoints accept a JSON body with the Portal account's username and password.

The frontend currently requests the application API at http://localhost:3001/api. The Portal component on port 8000 does not supply all login, conversation, and Gemini APIs used by the frontend. A complete FastAPI startup guide and pinned Python dependencies will accompany the unified application API.

## Configuration

The existing application uses these settings. FastAPI configuration loading will be documented with the unified backend.

| Variable | Purpose |
| --- | --- |
| PORT | Application API port; the frontend currently expects 3001 |
| DB_HOST | MySQL hostname |
| DB_PORT | MySQL port configured on the local machine |
| DB_USER | MySQL application username |
| DB_PASSWORD | MySQL password |
| DB_NAME | Application database name |
| JWT_SECRET | JWT signing secret |
| GEMINI_API_KEY | Gemini API credential |
| PORTAL_ENCRYPTION_KEY | Key for reversible encryption of Portal credentials; the existing format expects 32 UTF-8 bytes |

Keep real credentials in local configuration and out of version control. Student passwords and authentication tokens must not appear in AI prompts or public documentation.

## Usage

Once all application services are configured and running:

1. Sign in with a student ID and password. Local sign-in alone does not verify a Portal account.
2. Open the user menu and verify the Portal account before requesting a personal schedule.
3. Create a conversation and ask a question, such as “Mình là ai?” or “Xem lịch học tuần này.”
4. Read schedule tables and reopen conversations from the history sidebar.
5. Rename, pin, or delete conversations as needed.

## Current limitations

- **Conversation context:** Messages are stored, but previous turns are not yet supplied to Gemini.
- **Dates:** Chat routing recognizes some day/week expressions but still queries the current date. “Tomorrow” and specific dates are not fully supported in chat. The Portal component accepts an explicit date.
- **Knowledge sources:** There is no curated UTH document index or citation pipeline yet. AI responses about regulations and notices require verification.
- **Student data:** Grades, tuition, and a dedicated exam-schedule integration are not implemented. The “exam schedule” keyword currently follows the class-schedule route.
- **Connectivity:** Gemini and Portal require Internet access. Portal availability and response changes can affect retrieval.
- **Credentials:** The current design stores reversibly encrypted credentials for Portal access. Account separation and credential lifecycle improvements are part of backend development.
- **Local scope:** Frontend API addresses and application CORS settings target localhost. Other-device access requires configuration changes.

## Roadmap

- [ ] Complete the unified Python/FastAPI API for authentication, conversations, messages, and Gemini access.
- [ ] Standardize configuration, example environment files, database setup, and reproducible Python dependencies.
- [ ] Correct date interpretation and use Asia/Ho_Chi_Minh for student-facing scheduling.
- [ ] Add multi-turn context and bounded conversation summaries.
- [ ] Introduce AI tool calling with server-side authorization for personal-data retrieval.
- [ ] Add retrieval-augmented generation (RAG) over curated UTH documents, with citations and explicit handling of missing evidence.
- [ ] Explore grades, tuition, and dedicated exam schedules after validating data sources and access requirements.
- [ ] Add study planning, calendar export, and reminders; proactive reminders require a running background service.

---

Read this documentation in [Tiếng Việt](README.vi.md).
