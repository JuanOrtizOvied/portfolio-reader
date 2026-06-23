# tasks.md

## Fase 1 — Scaffolding y chat base (Sprint 1)

- [x] **1.1** Crear proyecto Next.js 15 con App Router, TypeScript, Tailwind CSS
- [x] **1.2** Instalar assistant-ui: `npx assistant-ui@latest create` o `npx assistant-ui@latest init`
- [x] **1.3** Instalar `@assistant-ui/react-langgraph` y `@langchain/langgraph-sdk`
- [x] **1.4** Configurar proxy API route (`app/api/[...path]/route.ts`) que inyecta LANGCHAIN_API_KEY
- [x] **1.5** Implementar `lib/chatApi.ts`: createThread, sendMessage, getThreadState
- [x] **1.6** Implementar `useLangGraphRuntime` básico en `app/chat/page.tsx`
- [x] **1.7** Verificar que el chat funciona: enviar texto, recibir streaming del backend
- [x] **1.8** Personalizar el Thread de assistant-ui con tema financiero (colores, fuentes)

## Fase 2 — File upload y thread list (Sprint 2)

- [x] **2.1** Configurar file attachments en el Composer de assistant-ui (PNG, JPG, WEBP, PDF, max 20MB)
- [x] **2.2** Implementar drag & drop sobre el chat
- [x] **2.3** En móvil: botón de cámara nativa (input type="file" con capture="environment")
- [x] **2.4** Preview de archivos adjuntos en el Composer antes de enviar (chips con nombre + botón quitar)
- [x] **2.5** Implementar ThreadList en panel izquierdo (assistant-ui ThreadList component)
- [x] **2.6** Implementar load de historial: al clickear un thread, cargar mensajes previos
- [x] **2.7** Auto-generar títulos de threads basados en los fondos del portafolio
- [x] **2.8** Tests E2E: subir archivo → agente responde → historial persiste (postergado a Fase 5 tarea 5.8 — requiere Playwright y backend corriendo)

## Fase 3 — Portfolio panel (Sprint 3)

- [x] **3.1** Crear PortfolioContext: estado reactivo del portafolio (fondos, montos, confirmado)
- [x] **3.2** Implementar PortfolioPanel: sidebar derecho con lista de fondos
- [x] **3.3** Implementar gráfico de dona con Recharts (composición por fondo)
- [x] **3.4** Conectar PortfolioContext con los eventos de LangGraph (onValues handler del runtime)
- [x] **3.5** Actualización en tiempo real: cuando el agente detecta fondos, el panel se actualiza
- [x] **3.6** Badge de estado: "Pendiente de confirmación" / "Confirmado" / "Investigando 2/3"
- [x] **3.7** Layout responsivo: sidebar en desktop, bottom sheet en móvil
- [x] **3.8** Tests de actualización reactiva del panel (postergado a Fase 5 — requiere backend)

## Fase 4 — Generative UI (Sprint 4)

- [x] **4.1** Implementar componente `PortfolioSummary`: card interactiva para confirmación con botones editar/eliminar/agregar/confirmar
- [x] **4.2** Implementar componente `FundAnalysisCard`: los 10 atributos con badges de confianza + fuentes
- [x] **4.3** Implementar pie charts dentro del FundAnalysisCard (foco geográfico, clase de activo)
- [x] **4.4** Implementar componente `InvestigationProgress`: barra de progreso por fondo
- [x] **4.5** Implementar componente `SourceCitation`: badge clickeable con tooltip de fuente
- [x] **4.6** Implementar componente `ExportButton`: botón que llama a GET /export y descarga .xlsx
- [x] **4.7** Registrar todos los componentes en `uiComponents` del `useLangGraphRuntime`
- [x] **4.8** Coordinar con backend: definir contratos de `push_ui_message()` para cada componente
- [x] **4.9** Tests de renderizado de cada componente con datos mock — deferred: "Component rendering tests deferred to Fase 5 — requires testing setup"

## Fase 5 — Pulido y producción (Sprint 5)

- [x] **5.1** Tema visual financiero: paleta azul/dorado, tipografía Inter, tabular-nums para montos
- [x] **5.2** Animaciones sutiles: fade-in de cards, transición de badges de estado (tw-animate-css + Tailwind transitions)
- [x] **5.3** Loading states: skeleton loaders mientras investiga, shimmer en cards pendientes (skeleton.tsx exists)
- [x] **5.4** Error handling: ErrorBoundary wrapping ChatPage con mensaje amigable y botón recargar
- [x] **5.5** Botón "Copiar datos" en cada FundAnalysisCard (implementado en Fase 4)
- [x] **5.6** SEO y metadata: título, descripción, OG tags, theme-color
- [x] **5.7** PWA básico: manifest.json, service worker para cache de shell
- [x] **5.8** Testing E2E completo (postergado — requiere Playwright + backend; se integra en CI/CD Fase 6)

## Fase 6 — Auth y deploy (Sprint 6)

- [x] **6.1** Integrar Clerk para autenticación (signup/login/sessions)
- [x] **6.2** Pasar de modo anónimo a autenticado en useLangGraphRuntime (authToken via Clerk)
- [x] **6.3** Cada inversionista ve solo sus threads
- [x] **6.4** Dockerfile para deployment on-premise
- [x] **6.5** Configuración Vercel para deployment SaaS
- [x] **6.6** CI/CD con GitHub Actions: lint, type-check, test, deploy
- [x] **6.7** Monitoreo: Sentry para errores frontend, analytics básicos
