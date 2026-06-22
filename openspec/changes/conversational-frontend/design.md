# design.md

## Stack tecnológico

| Componente | Tecnología | Por qué |
|---|---|---|
| Framework | **Next.js 15** (App Router) | Proxy API, SSR, deployment fácil |
| Chat UI | **assistant-ui** + `@assistant-ui/react-langgraph` | Adapter nativo para LangGraph, streaming, Generative UI, file attachments |
| Estilos | **Tailwind CSS** + **shadcn/ui** | assistant-ui se basa en shadcn, coherencia total |
| Gráficos | **Recharts** | Donut charts para composición, line charts para rentabilidad |
| Íconos | **Lucide React** | Incluido con shadcn/ui |
| Estado global | **React Context** + assistant-ui runtime | assistant-ui maneja estado del chat, nosotros el del portfolio panel |
| Tipado | **TypeScript** estricto | Schemas compartidos con el backend |
| Auth (v2) | **Clerk** o **Auth.js** | Para producción, sesiones de inversionistas |
| Deploy | **Vercel** o **Docker** | Vercel para SaaS, Docker para on-premise |

## Arquitectura de componentes

```
app/
├── layout.tsx                        # Root layout con font + theme
├── page.tsx                          # Redirect a /chat
├── chat/
│   ├── layout.tsx                    # Chat layout: sidebar + main + panel
│   └── page.tsx                      # <MyRuntimeProvider> + <Thread>
├── api/
│   └── [...path]/
│       └── route.ts                  # Proxy a LangGraph backend (inyecta API keys)
├── components/
│   ├── assistant-ui/                 # Componentes de assistant-ui (scaffolded por CLI)
│   │   ├── thread.tsx                # Thread personalizado
│   │   ├── thread-list.tsx           # Lista de conversaciones
│   │   └── composer.tsx              # Input + file upload
│   ├── portfolio/
│   │   ├── portfolio-panel.tsx       # Panel lateral con composición
│   │   ├── portfolio-donut.tsx       # Gráfico de dona (Recharts)
│   │   ├── fund-chip.tsx             # Chip individual de fondo
│   │   └── portfolio-context.tsx     # Context para estado del portafolio
│   ├── generative-ui/                # Componentes ricos renderizados inline en chat
│   │   ├── portfolio-summary.tsx     # Card de resumen para confirmación (human-in-the-loop)
│   │   ├── fund-analysis-card.tsx    # Card completa de análisis de fondo
│   │   ├── investigation-progress.tsx # Barra de progreso
│   │   ├── source-citation.tsx       # Badge de fuente con tooltip
│   │   ├── export-button.tsx         # Botón de descarga Excel
│   │   └── index.ts                  # Registry de componentes para uiComponents
│   ├── charts/
│   │   ├── geographic-pie.tsx        # Pie chart de foco geográfico
│   │   ├── asset-class-pie.tsx       # Pie chart de clase de activo
│   │   └── confidence-badge.tsx      # Badge verde/amarillo/rojo
│   └── ui/                           # shadcn/ui components (button, card, badge, etc.)
├── lib/
│   ├── chatApi.ts                    # Cliente para LangGraph (createThread, sendMessage, getState)
│   ├── types.ts                      # Tipos compartidos (PortfolioFund, FundAnalysis, etc.)
│   └── utils.ts                      # Helpers (formatMoney, formatPercent)
└── styles/
    └── globals.css                   # Tailwind + tema financiero
```

## Integración con LangGraph

```typescript
// lib/chatApi.ts
import { Client } from "@langchain/langgraph-sdk";

const client = new Client({
  apiUrl: "/api",  // Proxy via Next.js API route
});

export const createThread = () => client.threads.create();
export const getThreadState = (threadId: string) =>
  client.threads.getState(threadId);
export const sendMessage = ({
  threadId,
  messages,
}: {
  threadId: string;
  messages: LangChainMessage[];
}) =>
  client.runs.stream(threadId, ASSISTANT_ID, {
    input: { messages },
    streamMode: "messages-tuple",
  });
```

```typescript
// app/chat/page.tsx
"use client";
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useLangGraphRuntime } from "@assistant-ui/react-langgraph";
import { Thread } from "@/components/assistant-ui/thread";
import { ThreadList } from "@/components/assistant-ui/thread-list";
import { PortfolioPanel } from "@/components/portfolio/portfolio-panel";
import { uiComponents } from "@/components/generative-ui";
import { createThread, getThreadState, sendMessage } from "@/lib/chatApi";

export default function ChatPage() {
  const runtime = useLangGraphRuntime({
    stream: async function* (messages, { initialize }) {
      const { externalId } = await initialize();
      if (!externalId) throw new Error("Thread not found");
      return sendMessage({ threadId: externalId, messages });
    },
    create: async () => {
      const { thread_id } = await createThread();
      return { externalId: thread_id };
    },
    load: async (externalId) => {
      const state = await getThreadState(externalId);
      return {
        messages: state.values.messages,
        uiMessages: state.values.ui,
        interrupts: state.tasks[0]?.interrupts,
      };
    },
    uiComponents,  // Generative UI: portfolio_summary, fund_analysis, etc.
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <div className="grid h-dvh grid-cols-[250px_1fr_320px] gap-x-2">
        <ThreadList />
        <Thread />
        <PortfolioPanel />
      </div>
    </AssistantRuntimeProvider>
  );
}
```

## Generative UI — Registry de componentes

```typescript
// components/generative-ui/index.ts
import { PortfolioSummary } from "./portfolio-summary";
import { FundAnalysisCard } from "./fund-analysis-card";
import { InvestigationProgress } from "./investigation-progress";
import { ExportButton } from "./export-button";

export const uiComponents = {
  renderers: {
    portfolio_summary: ({ data }) => <PortfolioSummary {...data} />,
    fund_analysis: ({ data }) => <FundAnalysisCard {...data} />,
    investigation_progress: ({ data }) => <InvestigationProgress {...data} />,
    export_button: ({ data }) => <ExportButton {...data} />,
  },
};
```

Cada componente se corresponde con un `push_ui_message()` del backend LangGraph:

```python
# Backend (LangGraph) — ejemplo
from langgraph.graph.ui import push_ui_message

async def present_results_node(state, config):
    for fund in state["fund_analyses"]:
        push_ui_message("fund_analysis", {
            "fund_name": fund["nombre_producto"]["value"],
            "attributes": fund,
        })
    push_ui_message("export_button", {
        "session_id": state["session_id"],
        "download_url": f"/api/v1/chat/{state['session_id']}/export",
    })
```

## Diseño visual

### Dirección estética

La app tiene estética de **private banking digital**: limpia, seria, con acentos dorados/ámbar que evocan confianza financiera. No es oscura ni gamificada. Fondo blanco con cards elevadas, tipografía clara, datos primero.

### Paleta de colores

| Uso | Color | Hex |
|---|---|---|
| Primario (acciones, links) | Azul profundo | #1A365D |
| Acento (montos, highlights) | Dorado/ámbar | #D4A847 |
| Confianza alta | Verde | #16A34A |
| Confianza media | Amarillo | #EAB308 |
| Confianza baja | Rojo | #DC2626 |
| Fondo principal | Blanco | #FFFFFF |
| Fondo cards | Gris claro | #F8FAFC |
| Texto primario | Gris oscuro | #1E293B |
| Texto secundario | Gris medio | #64748B |

### Fuentes

- Títulos y datos: Inter (sans-serif, excelente legibilidad de números)
- Cuerpo de texto: Inter
- Montos y porcentajes: tabular-nums para alineación

### Layout responsivo

```
DESKTOP (≥1024px)
┌──────────┬──────────────────────┬─────────────┐
│ Historial│       Chat           │  Portafolio  │
│ (250px)  │    (flexible)        │   (320px)    │
│          │                      │              │
│ Thread 1 │ 🤖 Hola, soy tu     │ Tu portafolio│
│ Thread 2 │    asesor...         │ (3 fondos)   │
│ Thread 3 │                      │ ┌──────────┐ │
│          │ 👤 Tengo fondos en   │ │  [DONUT] │ │
│          │    Credicorp y BBVA  │ └──────────┘ │
│          │                      │ Fund 1  42%  │
│          │ 🤖 [PortfolioSummary]│ Fund 2  25%  │
│          │                      │ Fund 3  33%  │
│          │ ╔════════════════╗   │              │
│          │ ║ 📎 archivo.pdf ║   │ ⏳ Pendiente │
│          │ ║ [Enviar]       ║   │              │
│          │ ╚════════════════╝   │              │
└──────────┴──────────────────────┴─────────────┘

MOBILE (<768px)
┌──────────────────────┐
│ ☰  Portfolio Advisor │ ← hamburger = historial, botón = panel
├──────────────────────┤
│                      │
│ 🤖 Hola, soy tu     │
│    asesor...         │
│                      │
│ 👤 [foto adjunta]    │
│    Mira mi estado    │
│    de cuenta         │
│                      │
│ 🤖 Veo 3 fondos:    │
│    [FundCard]        │
│    [FundCard]        │
│                      │
├──────────────────────┤
│ 📎 📷  [mensaje...]  │ ← composer con cámara
│              [Enviar]│
└──────────────────────┘
```

## Proxy API (Next.js)

```typescript
// app/api/[...path]/route.ts
import { NextRequest, NextResponse } from "next/server";

const LANGGRAPH_URL = process.env.LANGGRAPH_API_URL!;
const API_KEY = process.env.LANGCHAIN_API_KEY!;

export async function POST(req: NextRequest) {
  const path = req.nextUrl.pathname.replace("/api/", "");
  const body = await req.text();

  const response = await fetch(`${LANGGRAPH_URL}/${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-api-key": API_KEY,
    },
    body,
  });

  // Stream SSE responses through
  if (response.headers.get("content-type")?.includes("text/event-stream")) {
    return new NextResponse(response.body, {
      headers: {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
      },
    });
  }

  return NextResponse.json(await response.json());
}
```
