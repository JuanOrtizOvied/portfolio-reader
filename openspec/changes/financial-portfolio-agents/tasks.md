## tasks.md — Checklist de implementación

### Fase 1 — Infraestructura base (Sprint 1)

- [ ] **1.1** Inicializar proyecto Python con `pyproject.toml`, dependencias base (fastapi, langgraph, docling, pydantic, langchain-anthropic)
- [ ] **1.2** Definir modelos Pydantic: `PortfolioProduct`, `ExtractedField`, `ExtractionJob`, `Currency`, `ConfidenceLevel`
- [ ] **1.3** Crear app FastAPI con health check, CORS, y configuración de settings
- [ ] **1.4** Implementar `POST /api/v1/extract` con upload multipart y creación de job
- [ ] **1.5** Implementar `GET /api/v1/jobs/{job_id}` y `GET /api/v1/jobs/{job_id}/results`
- [ ] **1.6** Setup Docker Compose (FastAPI + PostgreSQL)
- [ ] **1.7** Tests de endpoints con httpx + pytest

### Fase 2 — Pipeline de ingesta (Sprint 2)

- [ ] **2.1** Implementar nodo `ingest`: detección de formato (PDF vs imagen), routing
- [ ] **2.2** Integrar Docling para PDFs con texto seleccionable: extraer texto + tablas como JSON
- [ ] **2.3** Integrar Docling OCR para PDFs escaneados e imágenes
- [ ] **2.4** Implementar tool VLM: enviar imagen a Claude Sonnet para extracción visual directa
- [ ] **2.5** Implementar nodo `classify`: detectar cuántos productos hay, segmentar contenido
- [ ] **2.6** Tests con fixtures reales (PDFs de Credicorp, BBVA, Sura)

### Fase 3 — Extracción con LLM (Sprint 3)

- [ ] **3.1** Diseñar prompt de extracción con schema Pydantic y few-shot examples peruanos
- [ ] **3.2** Implementar nodo `extract`: llamada a LLM con structured output
- [ ] **3.3** Implementar nodo `validate`: reglas de negocio (porcentajes, rangos, campos obligatorios)
- [ ] **3.4** Implementar ciclo retry: validate → re-extract con feedback del error
- [ ] **3.5** Tests de extracción contra golden files (output esperado vs output real)

### Fase 4 — Enriquecimiento web (Sprint 4)

- [ ] **4.1** Integrar Tavily/SerpAPI como herramienta de búsqueda web
- [ ] **4.2** Implementar nodo `enrich`: búsqueda para atributos faltantes o de baja confianza
- [ ] **4.3** Implementar caché semántica (evitar búsquedas duplicadas en batch)
- [ ] **4.4** Implementar nodo `consolidate`: agregar productos, generar JSON final
- [ ] **4.5** Tests de enriquecimiento con mocks de Tavily

### Fase 5 — Grafo LangGraph completo (Sprint 5)

- [ ] **5.1** Ensamblar el `StateGraph` completo con todos los nodos y edges condicionales
- [ ] **5.2** Agregar checkpointing (PostgresSaver) para recovery de jobs fallidos
- [ ] **5.3** Implementar procesamiento batch (múltiples archivos en un job)
- [ ] **5.4** Implementar WebSocket para streaming de progreso
- [ ] **5.5** Implementar export a Excel con openpyxl
- [ ] **5.6** Tests end-to-end del flujo completo

### Fase 6 — Producción y optimización (Sprint 6)

- [ ] **6.1** Observabilidad: integrar LangSmith para trazabilidad de agentes
- [ ] **6.2** Rate limiting y manejo de errores en APIs externas
- [ ] **6.3** Dockerfile optimizado, CI/CD con GitHub Actions
- [ ] **6.4** Documentación de API (OpenAPI auto-generada + guía de uso)
- [ ] **6.5** Load testing con portafolios reales (medir latencia, costos de API)

---