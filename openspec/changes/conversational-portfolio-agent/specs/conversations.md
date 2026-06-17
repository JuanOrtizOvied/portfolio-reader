## specs/conversation.md — Flujo conversacional

### Req-1: Recepción de documentos

El agente acepta archivos en cualquier momento de la conversación: capturas de pantalla (PNG, JPG, WEBP), PDFs de estados de cuenta, PDFs de hojas informativas de fondos, y documentos escaneados.

**Escenario 1.1 — Inversionista sube un estado de cuenta**
El inversionista envía un PDF de su estado de cuenta de Credicorp Capital. El agente lo procesa, identifica los fondos listados con sus montos, y le pregunta al inversionista: "Veo que tienes los siguientes fondos: Credicorp Crecimiento (S/ 50,000), Credicorp Conservador (S/ 30,000). ¿Es correcto? ¿Tienes fondos en otras gestoras?"

**Escenario 1.2 — Inversionista sube capturas de pantalla**
El inversionista envía 3 fotos de su celular mostrando su app de banca. Las imágenes están en ángulo y con calidad variable. El agente usa OCR/VLM para extraer la información visible y le pide confirmación de lo que pudo leer.

**Escenario 1.3 — Inversionista sube hojas informativas**
El inversionista adjunta PDFs de hojas informativas (fact sheets) de sus fondos. El agente las identifica como fuente primaria de información y extrae los atributos directamente de ellas, marcándolos con alta confianza.

**Escenario 1.4 — Inversionista describe su portafolio verbalmente**
El inversionista escribe: "Tengo fondos en Credicorp y BBVA, en Credicorp tengo el fondo Crecimiento con 50 mil soles y en BBVA el fondo Agresivo con 20 mil dólares." El agente estructura esta información y pide confirmación.

### Req-2: Iteración sobre la composición

El agente NO asume que tiene toda la información. Siempre confirma con el inversionista antes de proceder a la investigación.

**Escenario 2.1 — Portafolio incompleto**
El agente detecta que el estado de cuenta solo muestra fondos de una gestora y pregunta: "Este estado de cuenta es solo de Credicorp. ¿Tienes inversiones en otras gestoras? (BBVA, Sura, Scotia, Interseguro, etc.)"

**Escenario 2.2 — Monto no visible**
En una captura se ve el nombre del fondo pero no el monto invertido. El agente pregunta: "Pude identificar el fondo 'BBVA Agresivo' pero no el monto. ¿Cuánto tienes invertido en este fondo?"

**Escenario 2.3 — Confirmación final**
Antes de iniciar la investigación, el agente presenta un resumen:

```
Tu portafolio según lo que me has compartido:

1. Credicorp Crecimiento — S/ 50,000
2. Credicorp Conservador — S/ 30,000
3. BBVA Agresivo — USD 20,000

¿Es correcto? ¿Quieres agregar o modificar algo antes de que
investigue cada fondo en detalle?
```

### Req-3: Correcciones del inversionista

En cualquier momento el inversionista puede corregir información. El agente actualiza su estado interno y refleja los cambios.

**Escenario 3.1 — Corrección de monto**
"No, en Credicorp Crecimiento tengo 75 mil, no 50 mil." → El agente actualiza y confirma.

**Escenario 3.2 — Agregar fondo olvidado**
"Ah, también tengo un fondo en Sura, el Sura Ultra." → El agente lo agrega y vuelve a confirmar.

**Escenario 3.3 — Eliminar fondo**
"El fondo Conservador ya lo rescaté, quítalo." → El agente lo elimina.