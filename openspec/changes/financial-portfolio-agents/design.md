## design.md — Enfoque técnico

### Stack tecnológico

| Componente | Tecnología | Justificación |
|---|---|---|
| Orquestación de agentes | LangGraph v1.0+ | Flujos cíclicos, estado persistente, checkpointing, human-in-the-loop |
| API | FastAPI | Async nativo, WebSocket, OpenAPI docs, validación con Pydantic |
| Procesamiento de documentos | Docling (IBM) | OCR + detección de layout + tablas + export JSON/MD en un solo paquete |
| VLM para imágenes | Claude Sonnet 4.6 / GPT-4o | Interpretación visual directa de documentos complejos |
| LLM para extracción | Claude Sonnet 4.6 | Extracción estructurada con Pydantic output schemas |
| Búsqueda web | Tavily / SerpAPI | Búsqueda programática para enriquecimiento |
| Base de datos | PostgreSQL + pgvector | Almacenamiento de jobs, resultados, y embeddings para caché semántica |
| Cola de tareas | Celery + Redis (o `asyncio` para MVP) | Procesamiento asíncrono de batch |
| Export | openpyxl | Generación de Excel |
| Validación | Pydantic v2 | Schemas tipados para cada atributo |

### Arquitectura de agentes (LangGraph)

El grafo de LangGraph tiene los siguientes nodos:

```
[Ingest] → [Classify] → [Extract] → [Validate] → [Enrich] → [Consolidate]
              ↓                          ↓              ↓
         (multi-product)           (fails validation) (web search)
              ↓                          ↓              ↓
         [Split Products]         [Re-extract]    [Search Web]
                                       ↑              ↓
                                       └──────────────┘
```

**Nodo 1 — Ingest (Ingesta)**
- Recibe el archivo, detecta formato
- Si es PDF: usa Docling para extraer texto + tablas + imágenes
- Si es imagen: usa VLM directamente o Docling OCR
- Output: texto estructurado por secciones/páginas

**Nodo 2 — Classify (Clasificación)**
- Identifica cuántos productos hay en el documento
- Segmenta el contenido por producto
- Si hay un solo producto, pasa directo
- Si hay múltiples, ejecuta Split Products y rutea cada uno por separado

**Nodo 3 — Extract (Extracción)**
- LLM con schema Pydantic extrae los 10 atributos
- Usa few-shot examples con portafolios peruanos reales
- Prompt incluye el formato exacto esperado para cada atributo
- Output: `PortfolioProduct` parcialmente completado

**Nodo 4 — Validate (Validación)**
- Verifica reglas de negocio:
  - Porcentajes suman ~100%
  - Comisión está en rango razonable (0.1% - 10%)
  - Moneda es PEN o USD
  - Campos obligatorios no están vacíos
- Si falla: rutea a Re-extract con feedback específico del error
- Máximo 2 reintentos

**Nodo 5 — Enrich (Enriquecimiento)**
- Para cada atributo con confianza "low" o vacío:
  - Busca en web: `"{nombre_producto}" "{nombre_administrador}" ficha técnica comisión`
  - Parsea resultados y extrae el dato faltante
- Guarda en caché semántica para evitar búsquedas duplicadas

**Nodo 6 — Consolidate (Consolidación)**
- Agrupa todos los productos extraídos
- Genera el JSON final y el Excel
- Marca el job como completado

### Modelo de datos (Pydantic)

```python
from pydantic import BaseModel, Field
from enum import Enum
from typing import Optional

class Currency(str, Enum):
    PEN = "PEN"
    USD = "USD"

class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

class ExtractedField(BaseModel):
    value: Any
    confidence: ConfidenceLevel
    source: str = "document"  # "document", "web", "inferred"
    source_url: Optional[str] = None

class PortfolioProduct(BaseModel):
    nombre_producto: ExtractedField
    foco_geografico: ExtractedField          # value: dict[str, float]
    clase_activo: ExtractedField             # value: dict[str, float]
    subyacente: ExtractedField               # value: dict[str, float]
    comision_sin_igv: ExtractedField         # value: float (porcentaje)
    moneda: ExtractedField                   # value: Currency
    nombre_administrador: ExtractedField
    nombre_gestor: ExtractedField
    liquidez: ExtractedField                 # value: str
    rentabilidad: ExtractedField             # value: dict o str

class ExtractionJob(BaseModel):
    job_id: str
    status: str  # "pending", "processing", "completed", "failed"
    products: list[PortfolioProduct] = []
    errors: list[str] = []
    progress: float = 0.0  # 0.0 a 1.0
```

### Estructura de carpetas del proyecto

```
portfolio-reader/
├── openspec/                        # ← OpenSpec artifacts
│   └── changes/
│       └── portfolio-extraction/
│           ├── proposal.md
│           ├── specs/
│           ├── design.md
│           └── tasks.md
├── src/
│   ├── api/                         # FastAPI
│   │   ├── main.py                  # App + routers
│   │   ├── routes/
│   │   │   ├── extract.py           # POST /extract, GET /jobs
│   │   │   └── export.py            # GET /export
│   │   ├── schemas/
│   │   │   ├── product.py           # PortfolioProduct, ExtractionJob
│   │   │   └── requests.py          # Upload schemas
│   │   └── websocket.py             # WS para streaming de progreso
│   ├── agents/                      # LangGraph
│   │   ├── graph.py                 # StateGraph principal
│   │   ├── state.py                 # ExtractionState TypedDict
│   │   ├── nodes/
│   │   │   ├── ingest.py            # Nodo Ingest
│   │   │   ├── classify.py          # Nodo Classify
│   │   │   ├── extract.py           # Nodo Extract
│   │   │   ├── validate.py          # Nodo Validate
│   │   │   ├── enrich.py            # Nodo Enrich (web search)
│   │   │   └── consolidate.py       # Nodo Consolidate
│   │   └── tools/
│   │       ├── docling_tool.py      # Wrapper de Docling
│   │       ├── vlm_tool.py          # Llamada a VLM para imágenes
│   │       ├── web_search_tool.py   # Tavily/SerpAPI wrapper
│   │       └── excel_export.py      # openpyxl export
│   ├── core/
│   │   ├── config.py                # Settings con pydantic-settings
│   │   ├── database.py              # PostgreSQL + async
│   │   └── cache.py                 # Caché semántica de búsquedas
│   └── prompts/
│       ├── extraction.py            # Prompt templates para extracción
│       ├── classification.py        # Prompt para clasificar productos
│       └── few_shots.py             # Ejemplos reales de portafolios PE
├── tests/
│   ├── fixtures/                    # PDFs e imágenes de ejemplo
│   ├── test_ingest.py
│   ├── test_extract.py
│   ├── test_validate.py
│   └── test_api.py
├── docker-compose.yml               # FastAPI + PostgreSQL + Redis
├── Dockerfile
├── pyproject.toml
└── README.md
```

---