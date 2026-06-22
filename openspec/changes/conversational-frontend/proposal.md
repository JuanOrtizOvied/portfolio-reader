# proposal.md

## Contexto

Ya tenemos definido el backend: un agente conversacional en LangGraph + FastAPI que recibe documentos de portafolios financieros, itera con el inversionista sobre la composición de su portafolio, investiga cada fondo (en documentos subidos y en la web), y devuelve un análisis estructurado con fuentes citadas. Ahora necesitamos el frontend.

## Problema

El backend expone endpoints de chat (POST /chat, WebSocket para streaming) pero no tiene interfaz visual. El inversionista necesita una forma intuitiva de:
- Conversar con el agente como si fuera un asesor financiero
- Subir documentos (fotos de celular, PDFs, hojas informativas) sin fricción
- Ver cómo se va construyendo su portafolio en tiempo real
- Recibir el análisis detallado de cada fondo con visualizaciones claras
- Exportar todo a Excel con un click

## Solución

Una aplicación web conversacional construida con Next.js + assistant-ui que se conecta directamente al backend LangGraph vía `useLangGraphRuntime`. La interfaz combina un chat central con un panel lateral que muestra el portafolio en construcción, usando Generative UI para renderizar componentes ricos (gráficos de composición, cards de fondos, tablas de atributos) inline dentro de la conversación.

## Decisiones de arquitectura clave

### ¿Por qué assistant-ui y no un chat desde cero?

assistant-ui es una librería open-source de React específica para interfaces de chat con IA. La razón principal es que tiene un adapter nativo para LangGraph (`@assistant-ui/react-langgraph`) que maneja automáticamente la conversión de formatos de mensaje entre LangChain y React, streaming SSE, interrupciones para human-in-the-loop, y Generative UI. Construir esto desde cero tomaría semanas; con assistant-ui son días.

Además ofrece out-of-the-box: file attachments, streaming con auto-scroll, retry de mensajes, rendering de markdown, code highlighting, keyboard shortcuts, y accesibilidad. Se basa en shadcn/ui y Tailwind CSS, así que todo es personalizable.

### ¿Por qué Next.js y no React puro?

El proxy API de Next.js permite inyectar las API keys del backend (LANGCHAIN_API_KEY) sin exponerlas al cliente. El App Router con Server Components permite pre-cargar la configuración de la app. Y el deployment en Vercel/Docker es trivial.

### ¿Por qué Generative UI?

El backend de LangGraph puede enviar `push_ui_message("portfolio_summary", {...data})` y el frontend renderiza automáticamente un componente React con esos datos, sin necesidad de parsear markdown. Esto permite mostrar gráficos de composición de cartera, cards de fondos con indicadores de confianza, tablas interactivas, y barras de progreso de investigación directamente en el chat.
