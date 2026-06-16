# OpenSpec Proposal: Portfolio Reader Agent System

## `/opsx:propose "sistema de agentes para leer portafolios financieros y extraer atributos de productos"`

---

## proposal.md — Por qué lo hacemos, qué cambia

### Problema

Las gestoras de fondos y SAFIs en Perú (Credicorp Capital, BBVA Asset Management, Sura, Scotia Fondos, etc.) publican sus portafolios como documentos PDF, imágenes PNG/JPG, o fichas técnicas escaneadas. Estos documentos contienen información valiosa sobre productos de inversión — distribución geográfica, clases de activo, subyacentes, comisiones, liquidez — pero están atrapados en formatos no estructurados con layouts variados: tablas, gráficos de pie, secciones de texto libre, y notas al pie.

Actualmente, extraer estos atributos requiere lectura manual documento por documento, lo que es lento, propenso a errores, y no escala.

### Solución

Un sistema multi-agente orquestado con LangGraph y expuesto vía FastAPI que:

1. Recibe documentos de portafolio en cualquier formato (PDF, PNG, JPG, WEBP)
2. Los procesa con OCR y modelos de visión para extraer texto y tablas
3. Usa agentes especializados para identificar y estructurar cada atributo del producto
4. Complementa información faltante buscando en la web (fichas técnicas, SMV, SBS)
5. Valida los datos extraídos contra reglas de negocio (porcentajes suman 100%, comisiones en rango, etc.)
6. Devuelve los datos en formato JSON estructurado y exportable a Excel

### Atributos a extraer por producto

| Atributo | Tipo | Ejemplo |
|---|---|---|
| Nombre de Producto | string | "Credicorp Crecimiento" |
| Foco Geográfico | dict[str, float] | {"Perú": 75, "Emergentes ex-Perú": 15, "Latam ex-Perú": 10} |
| Clase de Activo | dict[str, float] | {"Mercados públicos variable": 62.44, "Mercados públicos fijo": 21.78, "Efectivo": 15.06, "Otros": 0.72} |
| Subyacente | dict[str, float] | {"Cash": 2, "Bonos Perú": 17, "Bonos Corporativos IG": 8, "Acciones Perú": 73} |
| Comisión (sin IGV) | float | 3.25 |
| Moneda | enum | "PEN" o "USD" |
| Nombre Administrador | string | "Credicorp Capital" |
| Nombre Gestor | string | "Credicorp Capital" |
| Liquidez | string | "Mediano plazo" |
| Rentabilidad | dict o string | Histórica por periodo si está disponible |

---

## specs/ — Requisitos y escenarios

### specs/ingestion.md — Ingesta de documentos

**Req-1**: El sistema acepta archivos PDF (texto seleccionable y escaneado), PNG, JPG, y WEBP.

**Req-2**: Para PDFs con texto seleccionable, se extrae texto directamente con PyMuPDF/Docling sin OCR.

**Req-3**: Para PDFs escaneados e imágenes, se usa OCR vía Docling (con motor Tesseract o EasyOCR) o un VLM (Claude/GPT-4o) para extracción visual directa.

**Req-4**: El sistema detecta automáticamente si un PDF es escaneado o tiene texto seleccionable.

**Req-5**: Se soporta el procesamiento por lotes (batch) de múltiples documentos.

**Escenario 1 — PDF con tablas complejas**:
Un portafolio de Credicorp Capital tiene una tabla con celdas fusionadas que muestra la distribución por clase de activo. Docling detecta la estructura de la tabla y la convierte en datos tabulares. El agente de extracción mapea cada fila a los atributos correspondientes.

**Escenario 2 — Imagen de ficha técnica**:
Una foto de celular de una ficha de Scotia Fondos en formato JPG. El VLM (Claude Sonnet) interpreta la imagen directamente y extrae los atributos visibles. El agente de búsqueda web complementa la comisión que no aparecía en la imagen.

**Escenario 3 — PDF multi-página multi-producto**:
Un catálogo de BBVA con 15 fondos en 30 páginas. El sistema segmenta por producto, procesa cada uno independientemente, y consolida los resultados.

### specs/extraction.md — Extracción de atributos

**Req-6**: El sistema extrae los 10 atributos definidos para cada producto identificado en el documento.

**Req-7**: Para cada atributo, el sistema indica un nivel de confianza (high/medium/low) y la fuente (documento, web, inferido).

**Req-8**: Los porcentajes de Foco Geográfico, Clase de Activo y Subyacente deben sumar ~100% (tolerancia ±2%).

**Req-9**: La comisión debe expresarse sin IGV. Si el documento muestra comisión con IGV, el sistema calcula: `comision_sin_igv = comision_con_igv / 1.18`.

**Req-10**: La moneda se normaliza a "PEN" (soles) o "USD" (dólares).

### specs/web-enrichment.md — Enriquecimiento web

**Req-11**: Cuando un atributo no se encuentra en el documento, el agente de búsqueda web consulta fuentes oficiales: sitio web de la gestora, SMV (Superintendencia del Mercado de Valores), SBS, y fichas técnicas públicas.

**Req-12**: El sistema mantiene una caché de búsquedas web para no repetir consultas idénticas en el mismo batch.

**Req-13**: Toda información obtenida de la web se marca con `source: "web"` y la URL de origen.

### specs/api.md — API REST

**Req-14**: Endpoint `POST /api/v1/extract` que acepta multipart/form-data con uno o más archivos.

**Req-15**: Endpoint `GET /api/v1/jobs/{job_id}` para consultar el estado de un procesamiento asíncrono.

**Req-16**: Endpoint `GET /api/v1/jobs/{job_id}/results` que devuelve los productos extraídos en JSON.

**Req-17**: Endpoint `GET /api/v1/jobs/{job_id}/export` que genera un archivo Excel con los resultados.

**Req-18**: WebSocket `ws /api/v1/jobs/{job_id}/stream` para progreso en tiempo real.

---