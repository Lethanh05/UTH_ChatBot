# UTH Chatbot

**English** | [Tiếng Việt](README.vi.md)

**An AI assistant for UTH students — conversations, personal information, and class schedules in one place.**

UTH Chatbot is a web application for students at the University of Transport Ho Chi Minh City (UTH). It combines Vietnamese-language conversations through Google Gemini with personal data retrieved from UTH Portal. Students can verify their Portal account, view class schedules, and manage conversation history through one interface.

The project is designed for local client–server use, with **React, Python/FastAPI, and MySQL** as its architecture. Gemini and Portal features require Internet access.

> **Status:** The Python/FastAPI backend provides the current login, conversation, Gemini, and Portal workflows. Multi-turn AI, document retrieval, and additional student tools remain in the roadmap.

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

The backend groups application APIs, AI logic, and Portal integration into one FastAPI service, organized into modules by responsibility.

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
| Backend architecture | Python, FastAPI, Uvicorn | Application API and Portal integration |
| Validation and Portal access | Pydantic, curl_cffi | Request validation and Portal HTTP requests |
| Database | MySQL | The students, conversations, and messages tables |
| AI | Google Gemini API | Natural-language responses |
| Authentication | JWT | Authenticated access to application APIs |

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
│   ├── security.py       # JWT and password encryption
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

### Python backend

From the project root, create an environment and install the pinned dependencies:

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r server/requirements.txt
if (-not (Test-Path server/.env)) { Copy-Item server/.env.example server/.env }
~~~

Edit server/.env with your local MySQL connection and API credentials before starting. Keep your existing PORTAL_ENCRYPTION_KEY and JWT_SECRET when reusing an existing database and login sessions. MySQL must be running; startup creates missing tables and applies the existing schema updates automatically.

~~~powershell
.\.venv\Scripts\python.exe -m server
~~~

On Windows, server/Start.bat runs the same backend. The default API address is [http://localhost:3001/api](http://localhost:3001/api). Interactive API documentation: [http://localhost:3001/docs](http://localhost:3001/docs). The Portal integration runs inside this backend.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /api/health | Check server status |
| POST | /api/auth/login | Sign in or create a local chatbot account |
| GET / POST | /api/conversations | List or create conversations |
| GET / DELETE | /api/conversations/{id} | Read or delete an owned conversation |
| PATCH | /api/conversations/{id}/title | Rename a conversation |
| PATCH | /api/conversations/{id}/pin | Pin or unpin a conversation |
| POST | /api/conversations/{id}/messages | Send a message and save the bot response |
| POST | /api/portal/authenticate | Verify the signed-in student's Portal account |
| POST | /api/portal/schedule | Retrieve a class schedule using a JSON date value (YYYY-MM-DD) |

Protected routes use the Authorization header with a Bearer token returned by login. The Portal schedule endpoint returns a day; chat requests retain their existing day/week routing.

### Verification

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r server/requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
~~~

MySQL integration tests are skipped unless UTH_TEST_MYSQL_PORT is set. Run them against a dedicated local test instance:

~~~powershell
$env:UTH_TEST_MYSQL_PORT = "3308"
$env:UTH_TEST_MYSQL_USER = "root"
$env:UTH_TEST_MYSQL_PASSWORD = ""
.\.venv\Scripts\python.exe -m pytest -q
~~~

The test account needs database creation/deletion privileges. Tests create and remove an isolated database named uth_backend_test_<process-id>; they do not use server/.env credentials. Portal and Gemini calls are mocked in the test suite.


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
| JWT_SECRET | JWT signing secret |
| GEMINI_API_KEY | Gemini API credential |
| PORTAL_ENCRYPTION_KEY | Key for reversible encryption of Portal credentials; the existing format expects 32 UTF-8 bytes |

Keep real credentials in local configuration and out of version control. Student passwords and authentication tokens must not appear in AI prompts or public documentation.

Optional Portal proxies can be placed in server/proxies.txt, one proxy per line. Without that file, Portal requests use the machine's direct connection. This local file is excluded from Git.

## Usage

Once all application services are configured and running:

1. Sign in with a student ID and password. Local sign-in alone does not verify a Portal account.
2. Open the user menu and verify the Portal account before requesting a personal schedule.
3. Create a conversation and ask a question, such as “Mình là ai?” or “Xem lịch học tuần này.”
4. Read schedule tables and reopen conversations from the history sidebar.
5. Rename, pin, or delete conversations as needed.

## Current limitations

- **Conversation context:** Messages are stored, but previous turns are not yet supplied to Gemini.
- **Dates:** Chat routing recognizes some day/week expressions but still queries the current date. “Tomorrow” and specific dates are not fully supported in chat. The Portal schedule API accepts an explicit date.
- **Knowledge sources:** There is no curated UTH document index or citation pipeline yet. AI responses about regulations and notices require verification.
- **Student data:** Grades, tuition, and a dedicated exam-schedule integration are not implemented. The “exam schedule” keyword currently follows the class-schedule route.
- **Connectivity:** Gemini and Portal require Internet access. Portal availability and response changes can affect retrieval.
- **Credentials:** The current design stores reversibly encrypted credentials for Portal access. Account separation and credential lifecycle improvements are part of backend development.
- **Local scope:** Frontend API addresses and application CORS settings target localhost. Other-device access requires configuration changes.

## Roadmap

- [x] Provide the Python/FastAPI API for authentication, conversations, messages, and Gemini access.
- [x] Document configuration, an example environment file, database setup, and pinned Python dependencies.
- [ ] Correct date interpretation and use Asia/Ho_Chi_Minh for student-facing scheduling.
- [ ] Add multi-turn context and bounded conversation summaries.
- [ ] Introduce AI tool calling with server-side authorization for personal-data retrieval.
- [ ] Add retrieval-augmented generation (RAG) over curated UTH documents, with citations and explicit handling of missing evidence.
- [ ] Explore grades, tuition, and dedicated exam schedules after validating data sources and access requirements.
- [ ] Add study planning, calendar export, and reminders; proactive reminders require a running background service.

---

Read this documentation in [Tiếng Việt](README.vi.md).
