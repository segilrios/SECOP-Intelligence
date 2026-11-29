# T06 — Estado parcial

La función `secop.confirm_proposal` valida sesión, acción, caducidad, versión, hash recalculado e idempotencia, dentro de una transacción PostgreSQL. Su ejecución se restringe al rol `secop_approver` sin login y no existe endpoint de aprobación habilitado.

Con pglast 7.25 se analizaron sintácticamente las 24 sentencias del esquema, la migración de confirmación y el cuerpo PL/pgSQL. Este análisis no ejecuta la base de datos. Quedan pendientes identidad autenticada, integración con UI, semántica real de vigencia/adendas, y pruebas con PostgreSQL de concurrencia, permisos, fallos y replay.
