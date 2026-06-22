## specs/web-search.md — Búsqueda web e investigación

### Req-9: Estrategia de búsqueda

Para cada fondo, el agente ejecuta búsquedas orientadas:

- `"{nombre_fondo}" "{gestora}" ficha técnica` — para encontrar hojas informativas
- `"{nombre_fondo}" comisión administración` — para comisiones
- `"{nombre_fondo}" composición cartera` — para clase de activo y subyacente
- `site:smv.gob.pe "{nombre_fondo}"` — regulador peruano
- `site:{dominio_gestora} "{nombre_fondo}"` — sitio oficial

### Req-10: Dominios conocidos de gestoras peruanas

| Gestora | Dominio |
|---|---|
| Credicorp Capital | credicorpcapital.com |
| BBVA Asset Management | bbva.pe |
| Sura | sfrancisco.sura.pe, fondosura.pe |
| Scotia Fondos | scotiafondos.com.pe |
| Interseguro | interseguro.pe |
| AFP Integra | integra.com.pe |
| AFP Prima | prima.com.pe |
| AFP Profuturo | profuturo.com.pe |
| AFP Habitat | afphabitat.com.pe |

### Req-11: Caché de búsquedas

Las búsquedas web se cachean por sesión para no repetir queries idénticas cuando hay múltiples fondos de la misma gestora.