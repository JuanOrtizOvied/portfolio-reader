# tasks.md

## Fase 1 — Scaffolding y chat base (Sprint 1)

- [ ] **1.1** Crear proyecto Next.js 15 con App Router, TypeScript, Tailwind CSS
- [ ] **1.2** Instalar assistant-ui: `npx assistant-ui@latest create` o `npx assistant-ui@latest init`
- [ ] **1.3** Instalar `@assistant-ui/react-langgraph` y `@langchain/langgraph-sdk`
- [ ] **1.4** Configurar proxy API route (`app/api/[...path]/route.ts`) que inyecta LANGCHAIN_API_KEY
- [ ] **1.5** Implementar `lib/chatApi.ts`: createThread, sendMessage, getThreadState
- [ ] **1.6** Implementar `useLangGraphRuntime` básico en `app/chat/page.tsx`
- [ ] **1.7** Verificar que el chat funciona: enviar texto, recibir streaming del backend
- [ ] **1.8** Personalizar el Thread de assistant-ui con tema financiero (colores, fuentes)

## Fase 2 — File upload y thread list (Sprint 2)

- [ ] **2.1** Configurar file attachments en el Composer de assistant-ui (PNG, JPG, WEBP, PDF, max 20MB)
- [ ] **2.2** Implementar drag & drop sobre el chat
- [ ] **2.3** En móvil: botón de cámara nativa (input type="file" con capture="environment")
- [ ] **2.4** Preview de archivos adjuntos en el Composer antes de enviar (chips con nombre + botón quitar)
- [ ] **2.5** Implementar ThreadList en panel izquierdo (assistant-ui ThreadList component)
- [ ] **2.6** Implementar load de historial: al clickear un thread, cargar mensajes previos
- [ ] **2.7** Auto-generar títulos de threads basados en los fondos del portafolio
- [ ] **2.8** Tests E2E: subir archivo → agente responde → historial persiste

## Fase 3 — Portfolio panel (Sprint 3)

- [ ] **3.1** Crear PortfolioContext: estado reactivo del portafolio (fondos, montos, confirmado)
- [ ] **3.2** Implementar PortfolioPanel: sidebar derecho con lista de fondos
- [ ] **3.3** Implementar gráfico de dona con Recharts (composición por fondo)
- [ ] **3.4** Conectar PortfolioContext con los eventos de LangGraph (onValues handler del runtime)
- [ ] **3.5** Actualización en tiempo real: cuando el agente detecta fondos, el panel se actualiza
- [ ] **3.6** Badge de estado: "Pendiente de confirmación" / "Confirmado" / "Investigando 2/3"
- [ ] **3.7** Layout responsivo: sidebar en desktop, bottom sheet en móvil
- [ ] **3.8** Tests de actualización reactiva del panel

## Fase 4 — Generative UI (Sprint 4)

- [ ] **4.1** Implementar componente `PortfolioSummary`: card interactiva para confirmación con botones editar/eliminar/agregar/confirmar
- [ ] **4.2** Implementar componente `FundAnalysisCard`: los 10 atributos con badges de confianza + fuentes
- [ ] **4.3** Implementar pie charts dentro del FundAnalysisCard (foco geográfico, clase de activo)
- [ ] **4.4** Implementar componente `InvestigationProgress`: barra de progreso por fondo
- [ ] **4.5** Implementar componente `SourceCitation`: badge clickeable con tooltip de fuente
- [ ] **4.6** Implementar componente `ExportButton`: botón que llama a GET /export y descarga .xlsx
- [ ] **4.7** Registrar todos los componentes en `uiComponents` del `useLangGraphRuntime`
- [ ] **4.8** Coordinar con backend: definir contratos de `push_ui_message()` para cada componente
- [ ] **4.9** Tests de renderizado de cada componente con datos mock

## Fase 5 — Pulido y producción (Sprint 5)

- [ ] **5.1** Tema visual financiero: paleta azul/dorado, tipografía Inter, tabular-nums para montos
- [ ] **5.2** Animaciones sutiles: fade-in de cards, transición de badges de estado
- [ ] **5.3** Loading states: skeleton loaders mientras investiga, shimmer en cards pendientes
- [ ] **5.4** Error handling: mensajes amigables si el backend está caído, retry automático
- [ ] **5.5** Botón "Copiar datos" en cada FundAnalysisCard (formato tab-separated para pegar en Excel)
- [ ] **5.6** SEO y metadata: título, descripción, OG image
- [ ] **5.7** PWA básico: manifest.json, service worker para offline (muestra último portafolio)
- [ ] **5.8** Testing E2E completo: Playwright con flujo upload → chat → confirmar → investigar → exportar

## Fase 6 — Auth y deploy (Sprint 6)

- [ ] **6.1** Integrar Clerk para autenticación (signup/login/sessions)
- [ ] **6.2** Pasar de modo anónimo a autenticado en useLangGraphRuntime (authToken via Clerk)
- [ ] **6.3** Cada inversionista ve solo sus threads
- [ ] **6.4** Dockerfile para deployment on-premise
- [ ] **6.5** Configuración Vercel para deployment SaaS
- [ ] **6.6** CI/CD con GitHub Actions: lint, type-check, test, deploy
- [ ] **6.7** Monitoreo: Sentry para errores frontend, analytics básicos
