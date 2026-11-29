---
name: escritura-controlada
description: Aplica reglas y pruebas de escritura-controlada en SECOP Intelligence.
---
# escritura-controlada

Usar al implementar o revisar el módulo correspondiente. Leer diseno/CONTRATOS_HTTP.md y diseno/SEGURIDAD_Y_OPERACION.md.

Sin checkbox no POST. Backend valida acción, sesión, hash, versión, expiry e idempotencia en transacción. No tool de aprobación en LLM. Probar replay y otra sesión.

Cerrar tarea sólo con prueba real y evidencia TXX; documentar limitaciones. Si hay conflicto, SPEC y decisiones aprobadas prevalecen.
