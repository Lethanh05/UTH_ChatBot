# UTH Chatbot

**English** | [Tiếng Việt](README.vi.md)

**An AI assistant for UTH students — conversations, personal information, and class schedules in one place.**

UTH Chatbot is a web application for students at the University of Transport Ho Chi Minh City (UTH). Students can verify their Portal account, view class schedules, ask study questions and find cited guidance from public UTH material.

The project is designed for local client–server use, with **React, Python/FastAPI, and MySQL** as its architecture. Gemini and Portal features require Internet access.

> **Status:** The default setup supports guest chat. Signing in as a student requires an authorized Portal verification provider or existing fallback eligibility.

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
| Chatbot account | Check Portal first and create a student account after verified sign-in. Eligible accounts may use their app password during a Portal outage. |
| Portal verification | With an authorized provider, verify fresh credentials for the signed-in account and update the available name and faculty. |
| AI conversations | Ask study questions in Vietnamese or English. The optional model receives screened questions and minimal calendar context. The app handles private Portal data locally. |
| Class schedules | With an active Portal session, view classes by day or week, including their room, time and status. |
| Conversation history | Create, reopen, rename, pin, unpin, and delete conversations. Use the first user message as the initial title. |
| Storage and access | Store accounts, conversations, and messages in MySQL. Check conversation ownership against the signed-in account. |

## Architecture and technology

The application backend owns the API and AI logic. Portal connectivity is isolated behind a separate FastAPI adapter that only the backend should call using a shared secret.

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
    Chat --> Sources[Reviewed public UTH passages]
    AI --> Model[Local Ollama or optional Gemini]
    PortalService --> Portal[UTH Portal]
~~~

| Layer | Technology | Role |
| --- | --- | --- |
| Frontend | React, Vite, React Router | Web interface, development tooling, and routing |
| Styling | Tailwind CSS, Lucide React | Layout, styling, and icons |
| Backend architecture | Python, FastAPI, Uvicorn | Application API and Portal integration |
| Validation and Portal access | Pydantic, HTTPX | Request validation and Portal HTTP requests |
| Database | MySQL | The students, conversations, and messages tables |
| AI | Ollama or Gemini | Optional study answers and schedule proposals |
| Authentication | Server-side sessions, HttpOnly cookies | Authenticated access, expiry, and server-side sign-out |

Node.js and npm are required for the React/Vite frontend toolchain.

## Project structure

~~~text
UTH_ChatBot/
├── src/                  # React screens, components, routes, and assets
├── public/               # Public frontend assets
├── server/
│   ├── app.py            # FastAPI application and CORS
│   ├── __main__.py       # Backend launcher
│   ├── config.py         # Load server/.env
│   ├── database.py       # MySQL pool, tables, and existing schema updates
│   ├── security.py       # Session access control, password hashing, and legacy compatibility
│   ├── routes/           # Authentication, conversations, messages, Portal
│   ├── services/         # Gemini and Portal logic
│   ├── .env.example      # Configuration template
│   ├── requirements.txt  # Pinned backend dependencies
│   └── Start.bat         # Windows launcher
├── tests/                # API and data compatibility checks
├── package.json          # Frontend dependencies and scripts
├── vite.config.js        # Vite configuration
├── README.md             # English documentation
└── README.vi.md          # Vietnamese documentation
~~~

Local configuration, proxy lists, virtual environments, and generated files are excluded from Git.

## Local development

### Prerequisites

- Node.js and npm compatible with package.json.
- Python 3.12 or newer with venv and pip available.
- Local MySQL for application data.
- A configured model provider for AI responses. Direct schedule controls and reviewed public guidance work with AI off.
- An authorized verification provider and a valid Portal account for personal schedule retrieval.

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

### Python backend

From the project root, create an environment and install the pinned dependencies:

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r server/requirements.txt
if (-not (Test-Path server/.env)) { Copy-Item server/.env.example server/.env }
~~~

> The optional Portal adapters are separate local components and are not included in this repository. Skip the adapter setup for guest chat.

Edit server/.env with your MySQL connection and model settings if needed. To verify Portal credentials, choose and run one adapter: `Python_UTH` (port 8000) or `Python_UTH_Android` (port 8001). Set the same random PORTAL_ADAPTER_KEY in the selected adapter's `.env` and `server/.env`, and point `PORTAL_ADAPTER_URL` to that adapter. Expose adapters only on loopback or a private network, and use HTTPS when services communicate over a network. Leave the key empty when no authorized Portal connection is configured. Keep PORTAL_ENCRYPTION_KEY to read legacy credentials and saved Portal sessions. MySQL must be running. Startup creates missing tables and applies schema updates. Serve the frontend and its /api proxy on the same origin for browser sessions.

For a local setup, start the adapter in a separate terminal. Only configure it when you are authorized to use the Portal connection:

~~~powershell
Set-Location Python_UTH
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
~~~

Set PORTAL_ADAPTER_KEY in Python_UTH/.env to the same value as server/.env, then run:

~~~powershell
python -m uvicorn api_service:app --host 127.0.0.1 --port 8000
~~~

~~~powershell
.\.venv\Scripts\python.exe -m server
~~~

On Windows, server/Start.bat runs the application backend. The default API address is [http://localhost:3001/api](http://localhost:3001/api). Interactive API documentation: [http://localhost:3001/docs](http://localhost:3001/docs). The backend calls the separately running, access-controlled Portal adapter.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /api/health | Check server status |
| POST | /api/auth/login | Verify Portal credentials or check fallback eligibility during an outage |
| GET | /api/auth/session | Read the active app session without extending inactivity |
| POST | /api/auth/activity | Record user activity |
| POST | /api/auth/refresh | Rotate a remembered session without extending its deadline |
| POST | /api/auth/logout | Revoke the current app session |
| POST | /api/auth/guest | Start a temporary guest session |
| GET / POST | /api/conversations | List or create conversations |
| GET / DELETE | /api/conversations/{id} | Read or delete an owned conversation |
| PATCH | /api/conversations/{id}/title | Rename a conversation |
| PATCH | /api/conversations/{id}/pin | Pin or unpin a conversation |
| POST | /api/conversations/{id}/messages | Send a message and save the bot response |
| POST | /api/portal/authenticate | Verify fresh Portal credentials when a provider is available |
| POST | /api/portal/schedule | Retrieve classes with a JSON date (YYYY-MM-DD) and an optional day or week scope |
| GET | /api/portal/academic-summary | Read GPA and study progress from a verified UTH Android session |

Protected routes use the uth_session cookie. Mutating API requests require the X-UTH-Request header with value 1. Regular sessions expire after 8 hours or 30 minutes of inactivity. Remembered sessions have a fixed 30-day limit. Fallback sessions end no later than 7 days after the last Portal verification. The schedule API and chat use Vietnam time and Monday-to-Sunday weeks.

## Configuration

The backend loads these settings from server/.env. Existing process environment variables take precedence.

| Variable | Purpose |
| --- | --- |
| PORT | Application API port; the frontend currently expects 3001 |
| DB_HOST | MySQL hostname |
| DB_PORT | MySQL port configured on the local machine |
| DB_USER | MySQL application username |
| DB_PASSWORD | MySQL password |
| DB_NAME | Application database name |
| GEMINI_API_KEY | Gemini API credential |
| AI_PROVIDER | `off` by default. `ollama` uses a local model. `gemini` is optional for eligible deployments. |
| OLLAMA_MODEL | Name of a model already served by the local Ollama instance |
| GEMINI_FREE_TIER_CONFIRMED | Applies to eligible deployments with a confirmed free-tier project |
| AI_REQUESTS_PER_MINUTE, AI_REQUESTS_PER_DAY | Per-process limits for outgoing model requests |
| AI_MAX_INPUT_CHARS, AI_MAX_OUTPUT_TOKENS, AI_RETRIES | Request size, response size and retry bounds |
| PORTAL_ADAPTER_URL, PORTAL_ADAPTER_KEY | Internal Portal adapter URL and shared secret. Use HTTPS off-machine; keep the key empty to disable Portal verification. |
| PORTAL_ADAPTER_SOURCE | Set to `android` for an authorized adapter that issues UTH Android sessions, or `web` for a Portal web adapter. Verify the account again after setting or changing the source. |
| PORTAL_ENCRYPTION_KEY | Key material for encrypting Portal sessions and reading legacy app credentials during migration. Exactly 32 UTF-8 bytes. |

Keep real credentials in local configuration and out of version control. Student passwords and authentication tokens must not appear in AI prompts or public documentation.

## Usage

Once all application services are configured and running:

1. Sign in with a student ID and Portal password, or choose guest mode for general study questions.
2. When an authorized provider is available, open the user menu and verify the Portal account before requesting a personal schedule.
3. Create a conversation and ask a question, such as “Mình là ai?” or “Xem lịch học tuần này.”
4. Read schedule tables and reopen conversations from the history sidebar.
5. Rename, pin, or delete conversations as needed.

## Current limitations

- **Conversation context:** Schedule proposals can use the previous date range from the same conversation. Full transcripts stay in the app.
- **Dates:** Schedule chat recognizes common day and week expressions, explicit dates and short follow-ups in the same conversation. It asks for clarification when a date is ambiguous.
- **Knowledge sources:** The starter catalog covers selected public UTH guides. The app reports missing evidence for topics or programs outside the catalog.
- **Student data:** Grades, tuition and exam schedules require separate data sources. Exam-schedule requests are directed to UTH Portal.
- **Connectivity:** Gemini and Portal require Internet access. Portal availability and response changes can affect retrieval.
- **Credentials:** New app passwords use scrypt. A successful legacy login upgrades the account in place. Portal sessions live separately and do not use saved app passwords.
- **Local scope:** Frontend API addresses and application CORS settings target localhost. Other-device access requires configuration changes.

## Roadmap

- [x] Provide the Python/FastAPI API for authentication, conversations, messages, and Gemini access.
- [x] Document configuration, an example environment file, database setup, and pinned Python dependencies.
- [x] Correct date interpretation and use Asia/Ho_Chi_Minh for student-facing scheduling.
- [ ] Add multi-turn context and bounded conversation summaries.
- [x] Validate AI schedule proposals before retrieving data for the signed-in account.
- [x] Retrieve reviewed UTH passages and cite the applied sources. Expand catalog coverage as documents are verified.
- [ ] Explore grades, tuition, and dedicated exam schedules after validating data sources and access requirements.
- [ ] Add study planning, calendar export, and reminders; proactive reminders require a running background service.

---

Read this documentation in [Tiếng Việt](README.vi.md).
