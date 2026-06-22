## specs/api.md — API y endpoints

### Req-12: Interfaz conversacional vía API

- `POST /api/v1/chat` — enviar mensaje (texto y/o archivos adjuntos)
- `GET /api/v1/chat/{session_id}/history` — historial de la conversación
- `GET /api/v1/chat/{session_id}/portfolio` — estado actual del portafolio
- `GET /api/v1/chat/{session_id}/export` — exportar a Excel
- `DELETE /api/v1/chat/{session_id}` — cerrar sesión y limpiar datos

### Req-13: WebSocket para streaming

`ws /api/v1/chat/{session_id}/stream` — el agente transmite sus respuestas token por token, incluyendo indicadores de progreso cuando está investigando.

### Req-14: Upload de archivos

El endpoint de chat acepta multipart/form-data con:
- `message` (string, opcional) — texto del inversionista
- `files` (array de archivos, opcional) — PNG, JPG, WEBP, PDF

Ambos campos son opcionales pero al menos uno debe estar presente.