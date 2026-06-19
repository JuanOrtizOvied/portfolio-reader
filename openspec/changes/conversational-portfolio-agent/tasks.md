# tasks.md

## Fase 1 — Proyecto base y modelos (Sprint 1)

- [x] **1.1** Inicializar proyecto Python: `pyproject.toml` con dependencias (fastapi, langgraph, langchain-anthropic, docling, tavily-python, openpyxl, pydantic, python-multipart)
- [x] **1.2** Definir modelos Pydantic: `PortfolioFund`, `FundAttribute`, `FundAnalysis`, `ConversationState`
- [x] **1.3** Crear app FastAPI con health check, CORS, configuración
- [x] **1.4** Implementar `POST /api/v1/chat` con upload multipart (texto + archivos)
- [x] **1.5** Implementar `GET /api/v1/chat/{session_id}/history`
- [x] **1.6** Setup Docker Compose (FastAPI + PostgreSQL)
- [x] **1.7** Tests de endpoints con httpx + pytest

## Fase 2 — Grafo conversacional base (Sprint 2)

- [ ] **2.1** Definir `ConversationState` como TypedDict de LangGraph
- [ ] **2.2** Implementar nodo **ROUTER**: clasificar intent del mensaje (upload, modify, confirm, question, export, chat)
- [ ] **2.3** Implementar nodo **CHAT**: conversación general con system prompt del asesor financiero
- [ ] **2.4** Implementar nodo **CONFIRM_PORTFOLIO**: presentar resumen y pedir confirmación
- [ ] **2.5** Implementar nodo **UPDATE_PORTFOLIO**: agregar, modificar, eliminar fondos del estado
- [ ] **2.6** Ensamblar el StateGraph base con routing condicional
- [ ] **2.7** Tests del flujo conversacional: saludo → descripción verbal → confirmación

## Fase 3 — Procesamiento de documentos (Sprint 3)

- [ ] **3.1** Implementar nodo **PROCESS_DOCS**: detección de formato (PDF vs imagen)
- [ ] **3.2** Integrar Docling para PDFs con texto seleccionable
- [ ] **3.3** Integrar VLM (Claude Vision) para capturas de pantalla y PDFs escaneados
- [ ] **3.4** Implementar clasificador de documento: ¿es estado de cuenta o hoja informativa?
- [ ] **3.5** Para estados de cuenta: extraer lista de fondos + montos
- [ ] **3.6** Para hojas informativas: guardar como fuente prioritaria para investigación
- [ ] **3.7** Conectar PROCESS_DOCS al grafo principal
- [ ] **3.8** Tests con fixtures reales: PDFs de estados de cuenta, capturas de celular, hojas informativas

## Fase 4 — Investigación de fondos (Sprint 4)

- [ ] **4.1** Diseñar prompt de extracción con schema Pydantic, categorías predefinidas, y few-shots peruanos
- [ ] **4.2** Implementar sub-grafo **fund_research**: buscar en docs → buscar en web → extraer → validar
- [ ] **4.3** Integrar Tavily para búsqueda web con queries orientados a fondos peruanos
- [ ] **4.4** Implementar lógica de prioridad de fuentes: documento > web > inferencia
- [ ] **4.5** Implementar validación de reglas de negocio (porcentajes suman ~100%, comisión en rango, moneda válida)
- [ ] **4.6** Implementar caché de búsquedas web por sesión
- [ ] **4.7** Implementar nodo **INVESTIGATE**: orquestar investigación de todos los fondos con progreso
- [ ] **4.8** Tests de extracción contra golden files

## Fase 5 — Presentación y export (Sprint 5)

- [ ] **5.1** Implementar nodo **PRESENT_RESULTS**: formatear análisis completo con fuentes citadas
- [ ] **5.2** Implementar export a Excel con openpyxl (una hoja por fondo + hoja resumen)
- [ ] **5.3** Implementar `GET /api/v1/chat/{session_id}/export`
- [ ] **5.4** Implementar WebSocket para streaming de respuestas y progreso de investigación
- [ ] **5.5** Tests end-to-end del flujo completo: subir docs → conversar → confirmar → investigar → exportar

## Fase 6 — Refinamiento y producción (Sprint 6)

- [ ] **6.1** Checkpointing de LangGraph con PostgresSaver (recovery de sesiones interrumpidas)
- [ ] **6.2** Observabilidad: integrar LangSmith para trazabilidad del agente
- [ ] **6.3** Rate limiting en APIs externas (Tavily, Anthropic, OpenAI)
- [ ] **6.4** Manejo de errores robusto: reconexión, retries, fallback entre VLMs
- [ ] **6.5** Dockerfile optimizado, CI/CD con GitHub Actions
- [ ] **6.6** Documentación de API (OpenAPI) + guía de uso para inversionistas
- [ ] **6.7** Load testing: conversaciones concurrentes, documentos grandes, múltiples fondos