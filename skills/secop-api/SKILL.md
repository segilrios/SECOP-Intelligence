---
name: secop-api
description: Aplica reglas y pruebas de secop-api en SECOP Intelligence.
---
# secop-api

Usar al implementar o revisar el módulo correspondiente. Leer diseno/DATOS_INGESTA.md.

Valida metadatos antes de construir consultas; allowlist SoQL, fecha y orden estables, paginación, App Token seguro. Guarda muestra real y comprueba cardinalidad del join. Si 429 reintenta; no tratar error como vacío.

Cerrar tarea sólo con prueba real y evidencia TXX; documentar limitaciones. Si hay conflicto, SPEC y decisiones aprobadas prevalecen.
