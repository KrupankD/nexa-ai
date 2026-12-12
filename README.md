# Nexa AI

![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![React](https://img.shields.io/badge/React-18-087EA4) ![FastAPI](https://img.shields.io/badge/FastAPI-API-009688) ![License](https://img.shields.io/badge/license-MIT-purple)

A conversational workspace for general questions, coding, research, study, resume review, document Q&A, data analysis and writing. Each chat keeps its own history, assistant mode and document indexes. Switch between a local model and a hosted API by editing the backend environment.

**Live demo** · Add your Vercel URL here after deployment.

## Screenshots

![Nexa AI landing page](docs/landing.png)
![Nexa AI workspace](docs/workspace.png)
![Personal usage analytics](docs/analytics.png)

## Try it locally on Windows

1. Install **Python 3.12**, **Node.js 22.12 or later**, and **Git**. For a completely local model, install Ollama and start the Ollama app. Open PowerShell in the extracted **nexa-ai** directory. Run `dir` and check that you see `requirements.txt`, `backend`, and `frontend`.
2. Create the virtual environment, install Python dependencies, and create the backend configuration.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

   If PowerShell blocks activation, you can run every Python command through `.\.venv\Scripts\python.exe` directly. For example, run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. On macOS/Linux, use `python3 -m venv .venv`, `source .venv/bin/activate`, and `cp .env.example .env`.

3. Generate a secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Open the root `.env` and paste the result after `JWT_SECRET=`. Keep this secret stable across restarts.
4. Choose **one provider**. For the default Ollama configuration, download both models.

   ```powershell
   ollama pull llama3.2
   ollama pull nomic-embed-text
   ollama list
   ```

   Leave the Ollama app running. The first pull requires disk space and an internet connection. For OpenAI or Gemini, change `LLM_PROVIDER` and set `MODEL_API_KEY` to your provider-issued key instead. Select model IDs available to your account. Hosted services can charge for both generation and embeddings.

5. Initialize SQLite and start the API from the repository root.

   ```powershell
   python -m backend.app.models
   python -m uvicorn backend.app.main:app --reload --port 8000
   ```

   Open [API documentation](http://localhost:8000/docs). The server also initializes missing tables on startup. The health endpoint checks application availability. Sending a question and uploading a sample checks the configured model services.

6. In a **second PowerShell window**, open the same repository root and start the frontend.

   ```powershell
   cd frontend
   Copy-Item .env.example .env.local
   npm ci
   npm run dev
   ```

   Open [Nexa AI](http://localhost:5173). On Windows where npm.ps1 is blocked, use `npm.cmd ci` and `npm.cmd run dev`. Keep both terminal windows open.

## First conversation

Choose **Open workspace** for a guest session or **Create account** to upload files. Guest accounts can keep three conversations and complete ten answers. A guest token lasts one hour. Registered sessions last one day. Signing out clears the tab session. Registering creates a separate workspace.

- Choose a mode before the first turn. Choose a model in the header. Type a question and press Enter. Shift + Enter inserts a line break.
- Try **Document Question Answering** and attach `samples/observation-guide.pdf`. Ask “When is the reference gauge checked?” Inspect the returned passage and PDF page. Then ask “What brand is the gauge?” to evaluate abstention. PDF page numbers count from one.
- Try **Data Analysis Assistant** and attach `samples/monthly-sales.csv`. Expand the file to see four rows and the column means. Orders average **17**, and revenue averages **3,400**. Click a bar to inspect its value. The calculation uses Python statistics and parses numeric cells directly.
- Open **New chat** for a different mode or dataset. History search matches titles and message text. Use the pencil, trash and download controls in the conversation to rename, delete or export it as JSON. The export includes messages and retrieved source passages.
- Use the controls below each answer to copy or vote. Regenerate replaces the last completed answer only after success. Stopping an unfinished response retains the last saved conversation. Analytics shows completed generations including regenerations, current stored message counts, available token totals and the share of helpful votes.

## Features and implementation

| Feature | Implementation |
|---|---|
| Chat and memory | Asynchronous HTTP streaming, newline-delimited JSON events, last 24 stored messages, model allowlist, eight dedicated prompts |
| Workspace | Responsive React UI, Markdown, highlighted fenced code, suggestions, collapsible and searchable history, theme preference, profile menu |
| Retrieval | Provider-generated semantic vectors, normalized inner product in native FAISS, top four passages across the conversation's indexes, source text and PDF pages |
| Documents | PDF with text layer, DOCX paragraphs and tables, UTF-8 TXT, CSV with a unique header and a rectangular layout |
| Analytics | Per-account dashboard with response latency, reported token totals, document counts, feedback, mode and daily usage charts |
| Privacy | Owner checks on every conversation read/write, session-scoped JWT, salted scrypt passwords, parameterized SQL and transactionally stored FAISS bytes |

## Architecture

```mermaid
flowchart TD
    Browser["React + Vite + Tailwind"] --> API["FastAPI routes"]
    API --> Auth["JWT and ownership checks"]
    Auth --> Chat["Conversation service"]
    Auth --> Upload["Document processing"]
    Chat --> DB["SQLite"]
    Upload --> Index["FAISS indexes"]
    Index --> DB
    Chat --> Prompt["LangChain chat prompt"]
    Prompt --> Model["Ollama, OpenAI or Gemini"]
    Upload --> Model
    Model --> Stream["Response stream"]
    Stream --> Browser
```

## RAG workflow

```mermaid
flowchart TD
    File["Validated upload"] --> Pages["Extract pages or rows"]
    Pages --> Chunks["160-word chunks · 30-word overlap"]
    Chunks --> Vectors["Embedding API"]
    Vectors --> Store["Private FAISS index in SQLite"]
    Query["Question and recent user context"] --> Search["Cosine similarity search"]
    Store --> Search
    Search --> Match{"Passages above threshold?"}
    Match -->|Yes| Answer["Generate with numbered evidence"]
    Match -->|No| Missing["Report missing evidence"]
```

A similarity cutoff of 0.25 is a starting configuration. Evaluate it against the chosen embedding model. The application returns the retrieved passages for inspection. A model can still misinterpret evidence or cite an unrelated passage. The research mode works with conversation context and supplied files and has no web search tool.

## Repository map

```text
backend/app/
  main.py              Application startup, rate limits, logging, CORS
  config.py            Provider settings, secrets and storage
  models.py            SQLite schema, transactions and initialization
  schemas.py           Input validation
  routes/              Accounts, workspaces, streaming generation
  services/            Auth, provider integration, prompts, RAG, upload limits
frontend/
  index.html           Landing page
  public/              Landing styles
  src/                 React workspace, dashboard, API client and styles
samples/               Five small TXT, PDF, DOCX and CSV fixtures
tests/                 Unit, isolation, API and retrieval tests
evaluation/            Reference questions, live evaluation runner
docs/                  Screenshots and verification notes
.github/workflows/     Test and build automation
Dockerfile             Backend container
docker-compose.yml     Local two-service stack
render.yaml            Single-instance backend with persistent disk
```

## Configuration

| Variable | Scope | Meaning |
|---|---|---|
| JWT_SECRET | Backend | Required, random, at least 32 characters |
| LLM_PROVIDER | Backend | ollama (default), openai or gemini |
| MODEL_API_KEY | Backend | Hosted provider credential. Local Ollama normally needs none |
| CHAT_MODELS | Backend | Comma-separated model allowlist. First entry is default |
| EMBED_MODEL | Backend | Embedding model ID compatible with the configured endpoint |
| MODEL_BASE_URL | Backend | Optional trusted OpenAI-compatible base endpoint serving chat and embeddings |
| DATA_DIR | Backend | SQLite directory, default ./data |
| CORS_ORIGINS | Backend | Comma-separated exact frontend origins, without trailing slash |
| VITE_API_URL | Frontend | Public API origin. Rebuild after changing this value |

The included presets use llama3.2 / nomic-embed-text, gpt-4o-mini / text-embedding-3-small, or gemini-2.5-flash / gemini-embedding-001. Override IDs when provider availability changes. New model IDs must support streaming chat completions or embeddings as appropriate. After changing embedding models, start a fresh conversation and upload the documents again. A hosted provider receives prompts and document text during indexing and question answering.

## API reference

Interactive schemas are available at `/docs` and machine-readable OpenAPI at `/openapi.json`. Obtain a token from an auth route and send `Authorization: Bearer <token>` to private routes.

| Method | Route | Purpose |
|---|---|---|
| GET | /health, /config | Availability, modes and allowed models |
| POST | /auth/register, /auth/login | Email and password to session token |
| POST | /auth/guest | Limited guest token |
| GET, POST | /chats | Search with q or create with mode |
| GET, PATCH, DELETE | /chats/{cid} | Fetch full chat, set title or cascade delete |
| POST | /chats/{cid}/documents | Multipart upload under field file |
| POST | /chats/{cid}/stream | JSON with model, content and optional regenerate flag |
| PUT | /messages/{mid}/feedback | Set rating to 1 or -1 |
| GET | /analytics | Account-scoped totals and chart series |

Stream events are JSON objects separated by newlines. A delta appends text. A done event confirms persistence. An error event ends a failed turn. Close the HTTP request to stop generation. Model-generated token usage can be absent, in which case the dashboard displays a dash if no tokens have been reported.

## Testing and evaluation

From the activated environment in the root directory:

```powershell
python -m pytest -q tests
python -m evaluation.run
cd frontend
npm ci
npm run build
```

Pytest needs no model credentials. The end-to-end pipeline test replaces the remote HTTP transport with controlled responses and exercises extraction, embedding requests, FAISS, LangChain prompt assembly, follow-up history, streamed JSON, citation persistence and isolation checks in the suite. The evaluation command requires the configured **real** chat and embedding models. It reads the two sample TXT files and writes `evaluation/run.json` containing model IDs, source passages, actual answers and timings. See [verification notes](docs/verification.md).

| Metric | How to measure |
|---|---|
| Retrieval Precision@1 | One relevant returned document scores 1. An irrelevant or missing result scores 0 |
| Retrieval Recall@1 | Fraction of expected documents returned. Average over cases with a labeled source |
| Relevance | Human review: 1 if the reply addresses the question directly, otherwise 0 |
| Correctness | Human review: 1 if it agrees with the expected answer, including appropriate abstention |
| Faithfulness | For document cases, score 1 if all factual claims follow from the cited passages |
| Context retention | For the follow-up case, score 1 if the previously chosen team is correctly recalled |
| Average response latency | Mean elapsed time for retrieval and full generation. Pre-indexing is excluded |
| User satisfaction | Dashboard share of positive votes among rated answers, with vote count |

Fill applicable review fields in the generated JSON with 0 or 1. Leave inapplicable fields null and average only rated values. The six-question set is a smoke benchmark. Record model IDs, provider, date and settings when comparing runs.

## Docker

From the repository root, configure `.env` as above, then run `docker compose up --build`. Open localhost:5173. SQLite persists in the named volume. For host-based Ollama, set `MODEL_BASE_URL=http://host.docker.internal:11434/v1` and make the Ollama listener reachable from the container on your trusted host network. A cloud model requires no host networking setup. Use `docker compose down` to stop the stack.

## GitHub and deployment

1. Create an empty GitHub repository named **nexa-ai**. From the extracted root, run these commands. Replace YOUR-USERNAME with your GitHub handle.

   ```powershell
   git init -b main
   git add .
   git status
   git commit -m "Build Nexa AI conversational workspace"
   git remote add origin https://github.com/YOUR-USERNAME/nexa-ai.git
   git push -u origin main
   ```

2. Check the **Actions** tab for the backend tests and frontend build. The root .gitignore excludes credentials, user data, local environments and build outputs.
3. On Render, create a **Blueprint** from the repository and review `render.yaml`. It provisions one paid Docker web service with a persistent disk at /app/data. Enter a backend-only provider key and the exact intended Vercel production origin for CORS. Adjust the model/provider variables as needed. A hosted backend must reach its chosen model endpoint. Your laptop's localhost is unavailable from Render.
4. On Vercel, import the same repository. Set the root directory to **frontend**, framework to **Vite**, install command to **npm ci**, build command to **npm run build**, and output directory to **dist**. Set **VITE_API_URL** to the HTTPS Render origin and deploy. Only the API origin belongs in the frontend environment.
5. Update **CORS_ORIGINS** on Render to match the actual Vercel production origin and redeploy the backend if needed. Check /health and /docs, register, upload the sample PDF, ask a question, reload the page, and reopen the conversation. Replace the live demo placeholder above with the verified URL.

Vercel offers a Hobby plan subject to its terms. Render's default filesystem is ephemeral. Its persistent disk requires a paid service. Local development with Ollama avoids model API fees. Consult provider terms before enabling public usage. [Render disks](https://render.com/docs/disks) · [Vite deployment](https://vite.dev/guide/static-deploy.html) · [Gemini compatibility](https://ai.google.dev/gemini-api/docs/openai)

## Operational scope

Run one backend instance with one Uvicorn worker. Request windows and active-generation guards are process-local. The supplied limits are 15 auth requests and 150 other requests per minute per client IP. Configure a trusted reverse proxy to supply verified client addresses. A registered user can attach eight documents per chat. Uploads are bounded to 4 MiB, 150 PDF pages and 300 chunks per file. DOCX archive expansion is checked before parsing. CSV parsing caps rows at 10,000 and columns at 100. Scanned image-only PDFs need OCR before upload.

JWTs are kept in sessionStorage and expire server-side. Markdown rendering escapes raw HTML and blocks remote inline images in completed answers. The backend treats retrieved content as data, keeps tools and model endpoints server-controlled, and does not execute model-generated code. Set upstream provider spending caps, configure backups for the SQLite disk, and limit public access according to the deployment's operational needs.

## Future enhancements

Add account recovery and session revocation, OCR ingestion, asynchronous indexing with a worker pool, calibrated retrieval thresholds by corpus, and multi-instance coordination with PostgreSQL and Redis.

## License

MIT. See [LICENSE](LICENSE).
