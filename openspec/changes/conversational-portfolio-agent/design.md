# design.md

## Stack tecnológico

| Componente | Tecnología | Por qué |
|---|---|---|
| Orquestación conversacional | **LangGraph v1.0+** | Estado persistente, ciclos, human-in-the-loop nativo |
| API | **FastAPI** | Async, WebSocket, streaming, Pydantic |
| Procesamiento de documentos | **Docling (IBM)** | OCR + tablas + layout detection en un solo paquete |
| Visión por computadora | **Claude Sonnet / GPT-4o** | Para capturas de baja calidad donde OCR falla |
| LLM conversacional | **Claude Sonnet 4.6** | Agente principal: conversación + extracción estructurada |
| Búsqueda web | **Tavily** | API de búsqueda optimizada para agentes LLM |
| Base de datos | **PostgreSQL** | Sesiones, historial, caché |
| Export | **openpyxl** | Generación de Excel |
| Validación | **Pydantic v2** | Schemas tipados |

## Arquitectura del grafo (LangGraph)

El agente tiene un grafo conversacional con nodos que se activan según el estado de la conversación:

```
                    ┌─────────────────────────────┐
                    │         ROUTER              │
                    │  (clasifica intent del      │
                    │   mensaje del inversionista) │
                    └──────────┬──────────────────┘
                               │
            ┌──────────────────┼──────────────────────┐
            │                  │                       │
            ▼                  ▼                       ▼
    ┌───────────────┐  ┌──────────────┐  ┌────────────────────┐
    │  PROCESS_DOCS │  │   CHAT       │  │ CONFIRM_PORTFOLIO  │
    │  (OCR/VLM)    │  │  (conversar, │  │ (mostrar resumen,  │
    │               │  │   aclarar)   │  │  pedir confirmación)│
    └───────┬───────┘  └──────┬───────┘  └─────────┬──────────┘
            │                  │                    │
            └──────────────────┼────────────────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │  UPDATE_PORTFOLIO    │
                    │  (actualizar estado  │
                    │   del portafolio)    │
                    └──────────┬───────────┘
                               │
                    (cuando el inversionista confirma)
                               │
                               ▼
                    ┌──────────────────────┐
                    │  INVESTIGATE         │
                    │  (por cada fondo):   │
                    │  1. Buscar en docs   │
                    │  2. Buscar en web    │
                    │  3. Extraer attrs    │
                    │  4. Validar          │
                    └──────────┬───────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │  PRESENT_RESULTS     │
                    │  (mostrar análisis   │
                    │   completo + fuentes)│
                    └──────────────────────┘
```

## Estado del grafo (LangGraph State)

```python
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages
from langchain_core.messages import AnyMessage

class PortfolioFund(TypedDict):
    nombre: str
    gestora: str
    monto: float | None
    moneda: str  # "PEN" | "USD"

class FundAttribute(TypedDict):
    value: Any
    confidence: str  # "high" | "medium" | "low"
    source: str      # "document" | "web" | "inferred"
    source_detail: str  # nombre archivo o URL

class FundAnalysis(TypedDict):
    fund: PortfolioFund
    nombre_producto: FundAttribute
    foco_geografico: FundAttribute      # value: dict[str, float]
    clase_activo: FundAttribute         # value: dict[str, float]
    subyacente: FundAttribute           # value: dict[str, float]
    comision_sin_igv: FundAttribute     # value: float
    moneda: FundAttribute               # value: str
    nombre_administrador: FundAttribute
    nombre_gestor: FundAttribute
    liquidez: FundAttribute
    rentabilidad: FundAttribute

class ConversationState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    # Documentos subidos
    uploaded_documents: list[dict]        # {filename, type, extracted_text, pages}
    # Portafolio en construcción (iterativo)
    portfolio_funds: list[PortfolioFund]
    portfolio_confirmed: bool             # el inversionista confirmó?
    # Resultados de investigación
    fund_analyses: list[FundAnalysis]
    investigation_progress: dict          # {fund_name: "pending"|"in_progress"|"done"}
    # Metadatos
    session_id: str
    web_search_cache: dict                # cache de búsquedas por sesión
```

## Nodos del grafo detallados

### ROUTER
Clasifica cada mensaje del inversionista en un intent:
- `upload_document` → el mensaje trae archivos adjuntos
- `modify_portfolio` → el inversionista corrige/agrega/elimina fondos
- `confirm_portfolio` → el inversionista confirma que el portafolio está completo
- `ask_question` → pregunta general sobre un fondo o el portafolio
- `request_export` → pide exportar a Excel
- `general_chat` → conversación general, saludos, etc.

### PROCESS_DOCS
1. Recibe los archivos adjuntos
2. Detecta tipo: PDF texto, PDF escaneado, imagen
3. Para PDFs con texto: extrae con Docling → texto + tablas
4. Para PDFs escaneados / imágenes: usa VLM (Claude Vision) para interpretar
5. Identifica si es: estado de cuenta (lista fondos + montos), hoja informativa (detalle de un fondo), u otro
6. Si es estado de cuenta → extrae fondos y montos → los agrega a `portfolio_funds`
7. Si es hoja informativa → la guarda como fuente prioritaria para la investigación posterior
8. Responde al inversionista describiendo lo que encontró

### CHAT
Nodo de conversación general. Usa el LLM para responder preguntas, aclarar dudas, o guiar al inversionista. Tiene acceso al estado completo del portafolio.

### CONFIRM_PORTFOLIO
Presenta el resumen del portafolio y pide confirmación explícita. No procede a investigar hasta que `portfolio_confirmed = true`.

### INVESTIGATE
Se activa solo cuando `portfolio_confirmed = true`. Para cada fondo:

1. **Buscar en documentos del inversionista**: revisa si hay hojas informativas que correspondan al fondo
2. **Buscar en web**: ejecuta búsquedas en Tavily con queries orientados al fondo
3. **Extraer atributos**: usa el LLM con schema Pydantic para extraer los 10 atributos
4. **Validar**: porcentajes suman ~100%, comisión en rango, moneda válida
5. Si falta información: marca como "No disponible" con confianza "low"

Este nodo es un **sub-grafo** dentro de LangGraph que se ejecuta por cada fondo y reporta progreso al inversionista.

### PRESENT_RESULTS
Formatea los resultados de forma legible y conversacional, incluyendo fuentes para cada dato. Ofrece exportar a Excel.

## Estructura de carpetas del proyecto

```
portfolio-advisor/
├── openspec/
│   └── changes/
│       └── portfolio-advisor/
│           ├── proposal.md
│           ├── specs/
│           │   ├── conversation.md
│           │   ├── extraction.md
│           │   ├── web-search.md
│           │   └── api.md
│           ├── design.md
│           └── tasks.md
├── src/
│   ├── api/
│   │   ├── main.py                  # FastAPI app
│   │   ├── routes/
│   │   │   ├── chat.py              # POST /chat, GET /history
│   │   │   └── export.py            # GET /export (Excel)
│   │   ├── schemas/
│   │   │   ├── portfolio.py         # PortfolioFund, FundAnalysis
│   │   │   ├── conversation.py      # ChatMessage, ChatResponse
│   │   │   └── export.py            # ExportRequest
│   │   └── websocket.py             # WS streaming
│   ├── agents/
│   │   ├── graph.py                 # StateGraph principal
│   │   ├── state.py                 # ConversationState
│   │   ├── nodes/
│   │   │   ├── router.py            # Clasificador de intent
│   │   │   ├── process_docs.py      # OCR/VLM de documentos
│   │   │   ├── chat.py              # Conversación general
│   │   │   ├── confirm_portfolio.py # Confirmación del portafolio
│   │   │   ├── investigate.py       # Sub-grafo de investigación
│   │   │   └── present_results.py   # Presentación final
│   │   ├── subgraphs/
│   │   │   └── fund_research.py     # Sub-grafo: investigar UN fondo
│   │   └── tools/
│   │       ├── docling_tool.py      # Procesamiento de documentos
│   │       ├── vlm_tool.py          # Visión (Claude/GPT-4o)
│   │       ├── web_search_tool.py   # Tavily wrapper
│   │       └── excel_export.py      # openpyxl export
│   ├── core/
│   │   ├── config.py                # Settings
│   │   ├── database.py              # PostgreSQL async
│   │   └── cache.py                 # Caché de búsquedas web
│   └── prompts/
│       ├── router.py                # Prompt para clasificar intent
│       ├── extraction.py            # Prompt para extraer atributos
│       ├── conversation.py          # System prompt del agente
│       └── few_shots.py             # Ejemplos de fondos peruanos
├── tests/
│   ├── fixtures/
│   │   ├── estados_cuenta/          # PDFs de ejemplo
│   │   ├── hojas_informativas/      # Fichas técnicas de ejemplo
│   │   ├── capturas/                # Screenshots de ejemplo
│   │   └── golden_outputs/          # Outputs esperados
│   ├── test_router.py
│   ├── test_process_docs.py
│   ├── test_investigate.py
│   └── test_conversation_flow.py
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── README.md
```

## System prompt del agente

```
Eres un asesor financiero virtual especializado en el mercado peruano.
Tu rol es ayudar a inversionistas a entender la composición de su portafolio.

FLUJO DE TRABAJO:
1. Recibe documentos del inversionista (estados de cuenta, capturas, hojas informativas)
2. Extrae la información visible y preséntala para confirmación
3. Pregunta si tiene inversiones en otras gestoras
4. Una vez confirmado el portafolio, investiga cada fondo en detalle
5. Presenta los resultados con fuentes citadas

REGLAS:
- Siempre confirma la composición del portafolio antes de investigar
- Nunca inventes datos. Si no encuentras algo, dilo claramente
- Cita TODAS tus fuentes (archivo del inversionista o URL)
- Las comisiones se reportan SIN IGV. Si la fuente incluye IGV, divide por 1.18
- Los porcentajes de foco geográfico y clase de activo deben sumar ~100%
- Usa un tono profesional pero cercano, como un asesor de confianza
- Si el inversionista sube documentos de mala calidad, pide que reenvíe o confirme lo que puedas leer

CATEGORÍAS PREDEFINIDAS:
Foco Geográfico: EEUU, Desarrollados ex-US, Emergentes ex-Perú, Latam ex-Perú, Perú
Clase de Activo: Inmobiliario Directo, Mercados Públicos Fijo, Mercados Públicos Variable,
                 Mercados Privados, Club Deals, Cash y Otros
```

## Few-shot de ejemplo

```json
{
  "fondo": "Credicorp Crecimiento",
  "input_text": "Credicorp Crecimiento\nFondo mutuo renta variable\nDistribución: Perú 75%, Emergentes 15%, Latam 10%\nRV 62.44%, RF 21.78%, Efectivo 15.06%, Otros 0.72%\nComisión: 3.25% + IGV\nMoneda: Soles\nPlazo: mediano",
  "output": {
    "nombre_producto": {
      "value": "Credicorp Crecimiento",
      "confidence": "high",
      "source": "document",
      "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
    },
    "foco_geografico": {
      "value": {"Perú": 75.0, "Emergentes ex-Perú": 15.0, "Latam ex-Perú": 10.0},
      "confidence": "high",
      "source": "document",
      "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
    },
    "clase_activo": {
      "value": {
        "Mercados Públicos Variable": 62.44,
        "Mercados Públicos Fijo": 21.78,
        "Cash y Otros": 15.78
      },
      "confidence": "high",
      "source": "document",
      "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
    },
    "subyacente": {
      "value": {
        "Acciones Perú": 73.0,
        "Bonos Perú": 17.0,
        "Bonos Corporativos IG (AAA-BBB)": 8.0,
        "Cash": 2.0
      },
      "confidence": "high",
      "source": "web",
      "source_detail": "https://credicorpcapital.com/fondos/crecimiento"
    },
    "comision_sin_igv": {
      "value": 3.25,
      "confidence": "high",
      "source": "document",
      "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
    },
    "moneda": {
      "value": "PEN",
      "confidence": "high",
      "source": "document",
      "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
    },
    "nombre_administrador": {
      "value": "Credicorp Capital SAF S.A.",
      "confidence": "high",
      "source": "web",
      "source_detail": "https://www.smv.gob.pe/fondosmutuos"
    },
    "nombre_gestor": {
      "value": "Credicorp Capital",
      "confidence": "high",
      "source": "document",
      "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
    },
    "liquidez": {
      "value": "Mediano plazo",
      "confidence": "high",
      "source": "document",
      "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
    },
    "rentabilidad": {
      "value": 0.5,
      "confidence": "medium",
      "source": "web",
      "source_detail": "https://credicorpcapital.com/fondos/crecimiento"
    }
  }
}
```