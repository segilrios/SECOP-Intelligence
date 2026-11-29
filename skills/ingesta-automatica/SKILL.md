---
name: ingesta-automatica
description: Aplica reglas y pruebas de ingesta-automatica en SECOP Intelligence.
---
# ingesta-automatica

Usar al implementar o revisar el módulo correspondiente. Leer diseno/DATOS_INGESTA.md.

Separar descarga y monitor, .part/rename, SHA256, snapshot y upsert transaccional. Verificar reinicio y duplicados. No borrar originales ni importar outputs.

Cerrar tarea sólo con prueba real y evidencia TXX; documentar limitaciones. Si hay conflicto, SPEC y decisiones aprobadas prevalecen.
