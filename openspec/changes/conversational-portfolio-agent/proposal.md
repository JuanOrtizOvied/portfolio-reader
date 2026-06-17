# proposal.md

## Contexto

Los asesores financieros e inversionistas en Perú manejan portafolios compuestos por múltiples fondos mutuos de distintas gestoras (Credicorp Capital, BBVA Asset Management, Sura, Scotia Fondos, etc.). La información de cada fondo está dispersa en estados de cuenta (PDF, capturas de pantalla), hojas informativas, y sitios web de las gestoras. Comparar y analizar la composición real del portafolio requiere trabajo manual intensivo.

## Problema

No existe una herramienta que permita al inversionista subir sus documentos, conversar sobre la composición de su portafolio, y obtener automáticamente un análisis estructurado de cada fondo con datos verificados y fuentes citadas.

## Solución

Un **agente conversacional** construido con LangGraph y FastAPI que:

1. **Conversa** con el inversionista para entender la composición de su portafolio
2. **Recibe documentos** — capturas de pantalla (PNG, JPG), PDFs de estados de cuenta, hojas informativas de fondos
3. **Itera** con el inversionista para confirmar qué fondos tiene y cuánto tiene en cada uno
4. **Investiga** cada fondo — primero en el material proporcionado, luego buscando en internet
5. **Extrae** los 10 atributos clave de cada fondo con fuentes citadas
6. **Presenta** el análisis completo del portafolio de forma estructurada

## Diferencia clave vs un extractor batch

Este NO es un pipeline automatizado que recibe archivos y devuelve JSON. Es un **agente conversacional** que:

- Hace preguntas al inversionista si algo no queda claro
- Confirma la composición antes de investigar
- Explica de dónde obtuvo cada dato
- Permite al inversionista corregir o agregar información
- Mantiene el contexto de toda la conversación
