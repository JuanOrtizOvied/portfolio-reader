# Portfolio Reader

Conversational portfolio analysis agent for Peruvian investors. Upload account statements or fund fact sheets (PDF/image), chat with the AI to understand your portfolio, and export structured analysis.

## Architecture

- **Backend**: Python 3.11+ / FastAPI / LangGraph agent with Claude
- **Frontend**: Next.js 16 / TypeScript / assistant-ui / Recharts
- **Database**: PostgreSQL (async via asyncpg + SQLAlchemy)
- **LLM**: Anthropic Claude (via langchain-anthropic)
- **Web search**: Tavily
- **Auth**: Clerk (optional)
- **Monitoring**: Sentry (optional)

## Quick Start

```bash
# 1. Install backend dependencies
uv sync

# 2. Install frontend dependencies
cd web && npm install && cd ..

# 3. Install root dev dependencies (concurrently)
yarn install

# 4. Copy and fill environment variables
cp .env.example .env
# Edit .env with your API keys

# 5. Run both backend and frontend
yarn dev
```

This starts:
- **Backend** (LangGraph Platform): `http://localhost:8000` via `langgraph dev`
- **Frontend** (Next.js): `http://localhost:3000`

## Project Structure

```
portfolio-reader/
├── src/                          # Python backend
│   ├── agents/                   # LangGraph agent
│   │   ├── graph.py              # StateGraph definition and compilation
│   │   ├── state.py              # ConversationState TypedDict
│   │   ├── nodes/                # Graph nodes
│   │   │   ├── router.py         # Intent classifier (routes to other nodes)
│   │   │   ├── chat.py           # General conversation
│   │   │   ├── process_docs.py   # Document processing pipeline (OCR, extraction)
│   │   │   ├── confirm_portfolio.py
│   │   │   ├── update_portfolio.py
│   │   │   ├── investigate.py    # Fund research via web search
│   │   │   └── present_results.py
│   │   ├── subgraphs/
│   │   │   └── fund_research.py  # Per-fund research subgraph
│   │   └── tools/
│   │       ├── tavily_search.py  # Web search tool
│   │       └── validation.py     # Input validation
│   ├── api/                      # FastAPI application
│   │   ├── main.py               # App factory, lifespan, CORS
│   │   ├── routes/
│   │   │   ├── chat.py           # POST /api/v1/chat, GET /history
│   │   │   ├── export.py         # GET /api/v1/chat/{id}/export (.xlsx)
│   │   │   └── websocket.py      # WS streaming endpoint
│   │   ├── schemas/
│   │   │   ├── conversation.py   # Request/response models
│   │   │   └── portfolio.py      # Portfolio data models
│   │   └── services/
│   │       └── excel_export.py   # Excel workbook generation
│   ├── core/                     # Shared infrastructure
│   │   ├── config.py             # pydantic-settings configuration
│   │   ├── database.py           # asyncpg connection pool
│   │   ├── cache.py              # In-memory cache
│   │   ├── observability.py      # LangSmith tracing setup
│   │   ├── rate_limiter.py       # API rate limiting
│   │   └── resilience.py         # Retry/circuit breaker patterns
│   └── prompts/
│       └── extraction.py         # Prompt templates for data extraction
│
├── web/                          # Next.js 16 frontend
│   ├── app/
│   │   ├── layout.tsx            # Root layout (Inter font, Clerk, SEO)
│   │   ├── page.tsx              # Redirects to /chat
│   │   ├── globals.css           # Tailwind v4 theme (@theme inline)
│   │   ├── chat/
│   │   │   ├── page.tsx          # Main chat UI (useLangGraphRuntime)
│   │   │   └── layout.tsx        # Chat metadata
│   │   └── api/
│   │       └── [...path]/
│   │           └── route.ts      # Proxy to LangGraph backend
│   ├── components/
│   │   ├── assistant-ui/         # Scaffolded chat primitives
│   │   │   ├── thread.tsx        # Thread with composer
│   │   │   ├── thread-list.tsx   # Conversation history sidebar
│   │   │   ├── attachment.tsx    # File attachment display
│   │   │   ├── attachment-error-toast.tsx
│   │   │   ├── markdown-text.tsx
│   │   │   ├── reasoning.tsx
│   │   │   ├── tool-fallback.tsx
│   │   │   ├── tool-group.tsx
│   │   │   └── tooltip-icon-button.tsx
│   │   ├── generative-ui/        # Inline UI components (push_ui_message)
│   │   │   ├── registry.tsx      # Component registry for uiComponents
│   │   │   ├── index.ts          # Re-exports
│   │   │   ├── portfolio-summary.tsx   # HITL portfolio confirmation
│   │   │   ├── fund-analysis-card.tsx  # 10-attribute analysis card
│   │   │   ├── investigation-progress.tsx
│   │   │   ├── source-citation.tsx     # Source badge with tooltip
│   │   │   └── export-button.tsx       # Excel download trigger
│   │   ├── portfolio/            # Right sidebar
│   │   │   ├── portfolio-context.tsx   # React context + provider
│   │   │   └── portfolio-panel.tsx     # Fund list + donut chart
│   │   ├── charts/               # Recharts visualizations
│   │   │   ├── portfolio-donut.tsx     # Portfolio composition donut
│   │   │   ├── geographic-pie.tsx      # Geographic focus breakdown
│   │   │   ├── asset-class-pie.tsx     # Asset class breakdown
│   │   │   └── confidence-badge.tsx    # Green/yellow/red dot
│   │   ├── ui/                   # shadcn/ui primitives
│   │   │   ├── button.tsx
│   │   │   ├── avatar.tsx
│   │   │   ├── collapsible.tsx
│   │   │   ├── dialog.tsx
│   │   │   ├── skeleton.tsx
│   │   │   ├── tooltip.tsx
│   │   │   └── error-boundary.tsx
│   │   ├── clerk-provider-wrapper.tsx  # Conditional Clerk auth
│   │   └── service-worker-registrar.tsx
│   ├── lib/
│   │   ├── chatApi.ts            # LangGraph SDK client + thread adapter
│   │   ├── attachmentAdapter.ts  # File upload validation (20MB, PNG/JPG/PDF)
│   │   ├── auth.ts               # Server-side Clerk helpers
│   │   ├── types.ts              # Generative UI data contracts
│   │   └── utils.ts              # cn() utility
│   ├── public/
│   │   ├── manifest.json         # PWA manifest
│   │   └── sw.js                 # Service worker (cache shell)
│   ├── proxy.ts                  # Clerk middleware (Next.js 16)
│   ├── next.config.ts            # standalone output for Docker
│   ├── sentry.client.config.ts   # Sentry init (browser)
│   ├── sentry.server.config.ts   # Sentry init (server)
│   ├── Dockerfile                # Multi-stage production build
│   ├── vercel.json               # Vercel deployment config
│   ├── tsconfig.json
│   ├── eslint.config.mjs
│   ├── postcss.config.mjs
│   └── package.json
│
├── tests/                        # Python test suite
│   ├── conftest.py               # Shared fixtures
│   ├── test_graph.py             # Graph topology and routing
│   ├── test_process_docs.py      # Document processing pipeline
│   ├── test_investigation.py     # Fund research flow
│   ├── test_presentation.py      # Results presentation
│   ├── test_endpoints.py         # API endpoint integration
│   ├── test_phase6.py            # Checkpointing and resilience
│   └── load/
│       ├── locustfile.py         # Load testing with Locust
│       └── async_load_test.py    # Async load testing
│
├── .github/workflows/
│   ├── ci.yml                    # Backend CI (lint, type-check, test)
│   └── web-ci.yml                # Frontend CI (lint, tsc, build)
│
├── langgraph.json                # LangGraph Platform config
├── pyproject.toml                # Python project + dependencies
├── package.json                  # Root scripts (yarn dev runs both)
├── Dockerfile                    # Backend Docker image
├── docker-compose.yml            # Full stack (backend + postgres)
├── .env.example                  # Environment variables template
└── uv.lock                       # Python lockfile
```

## Environment Variables

### Backend (.env)

| Variable | Required | Description |
|----------|----------|-------------|
| `ANTHROPIC_API_KEY` | Yes | Anthropic API key for Claude |
| `TAVILY_API_KEY` | Yes | Tavily web search API key |
| `DATABASE_URL` | Yes | PostgreSQL connection string |
| `CLAUDE_MODEL` | No | Model name (default: `claude-sonnet-4-5`) |
| `DEBUG` | No | Debug mode (default: `false`) |
| `CORS_ORIGINS` | No | Allowed origins (default: localhost:3000,8000) |
| `LANGSMITH_API_KEY` | No | LangSmith tracing (leave empty to disable) |
| `LANGCHAIN_TRACING_V2` | No | Enable LangSmith tracing (default: `false`) |

### Frontend (web/.env)

| Variable | Required | Description |
|----------|----------|-------------|
| `LANGGRAPH_API_URL` | Yes | Backend URL (default: `http://localhost:8000`) |
| `LANGCHAIN_API_KEY` | Yes | API key injected server-side by the proxy |
| `NEXT_PUBLIC_LANGGRAPH_GRAPH_ID` | No | Graph name (default: `agent`) |
| `NEXT_PUBLIC_BASE_URL` | No | Base URL for metadata (default: `http://localhost:3000`) |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | No | Clerk auth (leave empty for anonymous mode) |
| `NEXT_PUBLIC_SENTRY_DSN` | No | Sentry error tracking (leave empty to disable) |

## Scripts

```bash
# Run both backend + frontend
yarn dev

# Backend only (LangGraph Platform on :8000)
yarn dev:backend

# Frontend only (Next.js on :3000)
yarn dev:frontend

# Backend via custom FastAPI (alternative, no LangGraph Platform API)
uv run uvicorn src.api.main:app --reload --port 8000

# Run tests
uv run pytest

# Lint + type-check (backend)
uv run ruff check src/ tests/
uv run mypy src/

# Lint + type-check (frontend)
cd web && npm run lint && npx tsc --noEmit
```

## License

MIT
