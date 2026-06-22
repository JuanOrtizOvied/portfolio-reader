## specs/extraction.md — Extracción de atributos por fondo

### Req-4: Atributos a extraer

Para cada fondo del portafolio, el agente debe obtener:

| # | Atributo | Tipo | Categorías predefinidas |
|---|---|---|---|
| 1 | Nombre de Producto | string | — |
| 2 | Foco Geográfico | dict[str, float] | EEUU, Desarrollados ex-US, Emergentes ex-Perú, Latam ex-Perú, Perú |
| 3 | Clase de Activo | dict[str, float] | Inmobiliario Directo, Mercados Públicos Fijo, Mercados Públicos Variable, Mercados Privados, Club Deals, Cash y Otros |
| 4 | Subyacente | dict[str, float] | Libre (lo que tenga el fondo) |
| 5 | Comisión (sin IGV) | float | Porcentaje anual |
| 6 | Moneda | enum | USD, PEN (Soles) |
| 7 | Nombre Administrador | string | Razón social de la SAF |
| 8 | Nombre Gestor | string | Empresa gestora |
| 9 | Liquidez | string | Corto/mediano/largo plazo, o días de rescate |
| 10 | Rentabilidad | float o dict | Porcentaje, idealmente por periodo |

### Req-5: Prioridad de fuentes de información

El agente busca información en este orden de prioridad:

1. **Material del inversionista** — hojas informativas, estados de cuenta subidos
2. **Búsqueda web** — sitio oficial de la gestora, SMV, SBS, fichas técnicas públicas
3. **Inferencia** — solo cuando no hay otra fuente, y se marca como "inferido"

### Req-6: Trazabilidad de fuentes

Cada dato extraído debe incluir:

- **Fuente**: "documento del inversionista", "web", o "inferido"
- **Detalle de fuente**: nombre del archivo o URL de donde se obtuvo
- **Nivel de confianza**: alto, medio, bajo

**Escenario 6.1 — Dato de hoja informativa**
El inversionista subió la hoja informativa de Credicorp Crecimiento. La comisión aparece como 3.25% + IGV. Fuente: "hoja-informativa-credicorp-crecimiento.pdf, página 2". Confianza: alta.

**Escenario 6.2 — Dato de búsqueda web**
La rentabilidad no aparece en ningún documento subido. El agente busca en la web y encuentra el dato en credicorpcapital.com. Fuente: "https://credicorpcapital.com/fondos/crecimiento". Confianza: media.

**Escenario 6.3 — Dato no encontrado**
El foco geográfico de un fondo muy pequeño no aparece en ninguna fuente. El agente lo marca como "No disponible" y le avisa al inversionista.

### Req-7: Comisión sin IGV

Si la fuente muestra comisión con IGV, el agente calcula: `comision_sin_igv = comision_con_igv / 1.18`. Si la fuente no especifica si incluye IGV, el agente pregunta o lo investiga en la web.

### Req-8: Presentación de resultados

Una vez completada la investigación de todos los fondos, el agente presenta los resultados de forma estructurada y conversacional:

```
📊 Análisis de tu portafolio

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. CREDICORP CRECIMIENTO — S/ 50,000

   Foco Geográfico:
   • Perú 75% | Emergentes ex-Perú 15% | Latam ex-Perú 10%

   Clase de Activo:
   • Mercados Públicos Variable 62.44% | Fijo 21.78%
   • Efectivo 15.06% | Otros 0.72%

   Subyacente:
   • Acciones Perú 73% | Bonos Perú 17%
   • Bonos Corp IG 8% | Cash 2%

   Comisión (sin IGV): 3.25%
   Moneda: Soles
   Administrador: Credicorp Capital SAF
   Gestor: Credicorp Capital
   Liquidez: Mediano plazo
   Rentabilidad: 0.5%

   📎 Fuentes:
   - hoja-informativa-credicorp.pdf (comisión, clase de activo)
   - credicorpcapital.com/fondos (rentabilidad, foco geográfico)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

2. BBVA AGRESIVO — USD 20,000
   [...]

¿Quieres que profundice en algún fondo o que exporte esto a Excel?
```